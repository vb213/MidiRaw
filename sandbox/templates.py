import os
import numpy as np

from utils import notename_to_index

NB = 84
# Harmonic offsets (in semitone bins) for partials 2..10.
HARMONIC_OFFSETS = (12, 19, 24, 28, 31, 34, 36, 38, 40)
MAX_AGE = 90


def _fill_rows(prof):
    """Forward-fill NaNs along the age axis, then back-fill leading NaNs.

    Frames where the note's own bin is still (almost) silent carry no usable
    ratio; they take the nearest meaningful value so the table can be indexed
    at any age without lookahead.
    """
    n = prof.shape[1]
    for r in range(prof.shape[0]):
        row = prof[r]
        last = np.nan
        for a in range(n):
            if np.isnan(row[a]):
                row[a] = last
            else:
                last = row[a]
        nxt = np.nan
        for a in range(n - 1, -1, -1):
            if np.isnan(row[a]):
                row[a] = nxt
            else:
                nxt = row[a]
        row[np.isnan(row)] = 0.0
    return prof


def _single_note_profiles():
    """Power-domain harmonic ratios r(age) = P[j+d] / P[j] per note."""
    raw = {}
    for fname in sorted(os.listdir("spectrograms/singlenotes")):
        name = fname[:-4]
        b = notename_to_index(name)
        s = np.loadtxt("spectrograms/singlenotes/" + fname)
        p = s ** 2
        prof = np.full((len(HARMONIC_OFFSETS), MAX_AGE), np.nan)
        den_all = p[:MAX_AGE, b]
        peak = den_all.max()
        ok = (den_all > 1e-12) & (den_all > 0.02 * peak)
        for hi, off in enumerate(HARMONIC_OFFSETS):
            if b + off >= p.shape[1]:
                continue
            num = p[:MAX_AGE, b + off]
            prof[hi, ok] = num[ok] / den_all[ok]
        raw[b] = _fill_rows(prof)
    return raw


def build_templates():
    """Return R of shape (NB, len(HARMONIC_OFFSETS), MAX_AGE), power ratios.

    Missing notes copy the profile of the nearest measured note.
    """
    raw = _single_note_profiles()
    keys = sorted(raw)
    R = np.zeros((NB, len(HARMONIC_OFFSETS), MAX_AGE))
    for j in range(NB):
        if j in raw:
            R[j] = raw[j]
        else:
            k = min(keys, key=lambda x: abs(x - j))
            R[j] = raw[k]
    return R


if __name__ == "__main__":
    R = build_templates()
    np.save("templates_power.npy", R)
    np.set_printoptions(precision=3, suppress=True, linewidth=200)
    for name in ["c4", "e4", "g3", "c3", "e2"]:
        j = notename_to_index(name)
        print(name, "power ratios k=2..10 at ages 5,10,20,40,70:")
        for age in [5, 10, 20, 40, 70]:
            print("  age %2d:" % age, R[j, :, age])
