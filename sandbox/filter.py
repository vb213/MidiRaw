"""Causal (online) note-activity filter for CQT magnitude spectrograms.

Every frame is processed once, in order, with a small fixed-size state, so the
algorithm maps directly onto a real-time C++ implementation:

  * power domain (p = s^2): energies of independent notes add in power
  * running global maximum ``gm``: adaptive level reference (no absolute units)
  * per-bin state machine  idle -> active -> idle  (a bin may re-attack)
  * onset gates: power jump (attack), level, local peak, harmonic explanation
  * harmonic explanation: an age-dependent partial-ratio template R tells how
    much power a partial of an already active note k puts into bin j = k+off.
    A candidate whose ratio p[j]/p[k] is compatible with that template is a
    partial, not a note of its own.
  * release: the bin decays faster than its own recent decay rate (string
    damped / note stopped) or drops below a floor relative to its run peak.
"""
import os

import numpy as np

NB = 84

# Partials 2..10 in semitone offsets above the fundamental.
HARMONIC_OFFSETS = (12, 19, 24, 28, 31, 34, 36, 38, 40)
MAX_AGE = 90

_TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "templates_power.npy")
_TEMPLATE = None
AGE_WIN = 1  # +- frames of age tolerance applied to the ratio table


def _template():
    """Age-dependent partial power ratios R[note, offset, age].

    R[k, i, a] = p[k + off_i] / p[k] expected a frames after note k starts.
    The raw table is smoothed with a running max over +-AGE_WIN frames so
    that a small timing offset between the template recording and the onset
    detected in a mix does not break the comparison, and it is clamped to a
    sane range.
    """
    global _TEMPLATE
    if _TEMPLATE is None:
        if os.path.exists(_TEMPLATE_PATH):
            raw = np.load(_TEMPLATE_PATH)
        else:
            from templates import build_templates
            raw = build_templates()
        R = np.minimum(np.array(raw, dtype=np.float64), 30.0)
        nage = R.shape[2]
        out = R.copy()
        for d in range(1, AGE_WIN + 1):
            if nage > d:
                out[:, :, d:] = np.maximum(out[:, :, d:], R[:, :, :-d])
                out[:, :, :-d] = np.maximum(out[:, :, :-d], R[:, :, d:])
        _TEMPLATE = out
    return _TEMPLATE


PARAMS = {
    "lvl": 0.06,       # level gate: amplitude >= lvl * sqrt(gm)
    "min_bin": 0,      # lowest note index that may start
    "relmax": 0.20,    # prominence: power >= relmax * frame max power
    "att": 2.0,        # onset: power >= att * previous power
    "lp": 1.50,        # local peak: amplitude >= lp * max(neighbours)
    "sup": 0.20,       # harmonic comb support: max partial >= sup * candidate
    "sup_bin": 55,     # ... only required for bins below this note index
    "hhi": 8.00,       # harmonic shadow: p[j] <= hhi * R * p[k] -> partial
    "harm": 1.0,       # 0 disables harmonic suppression completely
    "rel": 0.65,       # release: amplitude < rel * decay_ema * previous
    "floor": 0.010,    # release: amplitude < floor * sqrt(run peak)
    "dec_init": 0.98,  # initial per-bin decay ratio EMA
    "dec_alpha": 0.15,  # EMA factor of the decay ratio
    "adapt_min": 0.80,  # only ratio samples above this adapt the EMA
}

# comb support offsets (partials 2, 3, 4)
SUPPORT_OFFSETS = (12, 19, 24)


def _is_partial_of_bin(jloud, jnote):
    """True if bin ``jloud`` is a harmonic partial of note bin ``jnote``."""
    d = jloud - jnote
    for off in HARMONIC_OFFSETS:
        if abs(d - off) <= 1:
            return True
    return False


def filter(spectrum_sequence=None, spectrum=None, trace=None):
    """Turn a CQT magnitude spectrogram (T x 84) into a binary note matrix.

    If ``trace`` is a list, diagnostic tuples are appended for every
    activation / release decision (development aid, does not affect output).
    """
    s = spectrum_sequence if spectrum_sequence is not None else spectrum
    s = np.asarray(s, dtype=np.float64)
    if s.ndim == 1:
        s = s.reshape(1, -1)
    T, nb = s.shape
    out = np.zeros((T, nb), dtype=np.float64)

    P = PARAMS
    lvl = P["lvl"]
    min_bin = P["min_bin"]
    relmax = P["relmax"]
    att = P["att"]
    lp = P["lp"]
    sup = P["sup"]
    sup_bin = P["sup_bin"]
    hhi = P["hhi"]
    use_harm = P["harm"] > 0.0
    rel = P["rel"]
    floor = P["floor"]
    dec_init = P["dec_init"]
    dec_alpha = P["dec_alpha"]
    adapt_min = P["adapt_min"]

    R = _template() if use_harm else None
    noff = len(HARMONIC_OFFSETS)

    active = np.zeros(nb, dtype=bool)
    runpeak = np.zeros(nb)       # max power since the note started
    prev_v = np.zeros(nb)        # previous frame amplitude
    dec = np.full(nb, dec_init)  # EMA of the per-frame decay ratio
    age = np.zeros(nb, dtype=np.int64)  # frames since the activation

    gm = 0.0  # running global max power

    for t in range(T):
        v = s[t]
        p = v * v
        fm = float(p.max()) if nb else 0.0
        jm = int(np.argmax(p)) if nb else 0
        if fm > gm:
            gm = fm
        gmv = np.sqrt(gm)
        row = out[t]

        for j in range(nb):
            vj = v[j]
            pj = p[j]

            if active[j]:
                # ---------- sustained note: track decay rate and release
                if prev_v[j] > 0.0:
                    r = vj / prev_v[j]
                    if adapt_min < r < 1.0:
                        dec[j] = (1.0 - dec_alpha) * dec[j] + dec_alpha * r
                if pj > runpeak[j]:
                    runpeak[j] = pj
                age[j] += 1
                release = False
                if vj <= 1e-12:
                    release = True
                elif vj < floor * np.sqrt(runpeak[j]):
                    release = True
                elif prev_v[j] > 0.0 and vj < rel * dec[j] * prev_v[j]:
                    release = True
                if release:
                    active[j] = False
                    age[j] = 0
                    dec[j] = dec_init
                    if trace is not None:
                        trace.append((t, j, "off"))
                else:
                    row[j] = 1.0
                continue

            # ---------- idle bin: onset test
            if vj <= 0.0 or t == 0:
                continue
            if j < min_bin:
                continue
            if vj < lvl * gmv:
                continue
            if relmax > 0.0 and pj < relmax * fm:
                # a weak fundamental whose partial is the loudest bin of the
                # frame is still the note (low strings are fundamental weak)
                if not _is_partial_of_bin(jm, j):
                    continue
            if pj < att * (prev_v[j] * prev_v[j]):
                continue
            lo = v[j - 1] if j > 0 else 0.0
            hi = v[j + 1] if j + 1 < nb else 0.0
            if vj < lp * max(lo, hi):
                continue
            # harmonic comb support: a pitched note has partials above it
            if sup > 0.0 and j < sup_bin:
                acc = 0.0
                for off in SUPPORT_OFFSETS:
                    if j + off < nb and v[j + off] > acc:
                        acc = v[j + off]
                if acc < sup * vj:
                    if trace is not None:
                        trace.append((t, j, "nosup", round(acc / vj, 4)))
                    continue
            # harmonic shadow: p[j] compatible with a partial of an already
            # active lower note.  String inharmonicity displaces a partial by
            # up to one bin, so the three bins around each nominal offset are
            # tested against the same expected power.
            if use_harm:
                explained = False
                for i in range(noff):
                    off = HARMONIC_OFFSETS[i]
                    if j - off - 1 < 0:
                        break
                    for d in (-1, 0, 1):
                        k = j - off - d
                        if k < 0 or k >= j or not active[k]:
                            continue
                        a = age[k]
                        if a >= MAX_AGE:
                            a = MAX_AGE - 1
                        if pj <= hhi * R[k, i, a] * p[k]:
                            explained = True
                            break
                    if explained:
                        break
                if explained:
                    if trace is not None:
                        trace.append((t, j, "harm"))
                    continue

            active[j] = True
            age[j] = 0
            runpeak[j] = pj
            dec[j] = dec_init
            row[j] = 1.0
            if trace is not None:
                trace.append((t, j, "on"))

        prev_v[:] = v

    return out
