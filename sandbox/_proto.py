"""Scratch prototype: causal chord-note admission experiments.

Measures, over all chord files, how well a candidate rule reproduces the
groundtruth column set and the per-cell activity.  Not part of the pipeline.
"""
import numpy as np

import tune
import filter as F

OFFS = F.HARMONIC_OFFSETS


def polyphony(v, gmv, thresh=0.35, peak=1.2, partial=0.25):
    """Count strong, non-harmonic spectral peaks in one frame (causal)."""
    nb = v.shape[0]
    cnt = 0
    i = 1
    while i < nb - 1:
        vi = v[i]
        if vi < thresh * gmv:
            i += 1
            continue
        if vi < peak * (v[i - 1] if v[i - 1] > v[i + 1] else v[i + 1]):
            i += 1
            continue
        isp = False
        for off in OFFS:
            k = i - off
            if k >= 0 and v[k] >= partial * vi:
                isp = True
                break
        if not isp:
            cnt += 1
        i += 1
    return cnt


def run(s, P, trace=None, CP=None):
    """CP = optional dict of gate overrides used while the polyphony
    estimator reports a chord (adaptive polyphonic mode)."""
    R = F._template()
    T, nb = s.shape
    out = np.zeros((T, nb))
    active = np.zeros(nb, bool)
    age = np.zeros(nb, np.int64)
    runpeak = np.zeros(nb)
    prev_v = np.zeros(nb)
    dec = np.full(nb, P["dec_init"])
    pend = np.zeros(nb, np.int64)
    gm = 0.0
    poly = 0.0
    pa = P.get("poly_alpha", 0.35)
    phi = P.get("poly_hi", None)
    for t in range(T):
        v = s[t]
        p = v * v
        fm = float(p.max())
        if fm > gm:
            gm = fm
        gmv = np.sqrt(gm)
        jm = int(np.argmax(p))
        if phi is not None:
            c = polyphony(v, gmv)
            poly += pa * (min(c, 8) - poly)
        Q = CP if (CP is not None and phi is not None and poly >= phi) else P
        n_pend = Q["n_pend"]
        if trace is not None and phi is not None:
            trace.append((t, -1, "poly", round(poly, 3)))
        for j in range(nb):
            vj = v[j]
            pj = p[j]
            if active[j]:
                if prev_v[j] > 0:
                    r = vj / prev_v[j]
                    if Q["adapt_min"] < r < 1.0:
                        dec[j] = (1 - Q["dec_alpha"]) * dec[j] + Q["dec_alpha"] * r
                if pj > runpeak[j]:
                    runpeak[j] = pj
                age[j] += 1
                rel = vj <= 1e-12
                if not rel and vj < Q["floor"] * np.sqrt(runpeak[j]):
                    rel = True
                if not rel and prev_v[j] > 0 and vj < Q["rel"] * dec[j] * prev_v[j]:
                    rel = True
                if rel:
                    active[j] = False
                    age[j] = 0
                    dec[j] = Q["dec_init"]
                    if trace is not None:
                        trace.append((t, j, "off"))
                else:
                    out[t, j] = 1.0
                continue
            # ---- idle bin
            if t == 0 or vj <= 0 or j < Q["min_bin"]:
                pend[j] = 0
                continue
            if vj < Q["lvl"] * gmv:
                pend[j] = 0
                if trace is not None:
                    trace.append((t, j, "lvl"))
                continue
            if Q["relmax"] > 0 and pj < Q["relmax"] * fm:
                if not F._is_partial_of_bin(jm, j):
                    pend[j] = 0
                    if trace is not None:
                        trace.append((t, j, "relmax"))
                    continue
            if pend[j] == 0 and pj < Q["att"] * prev_v[j] ** 2:
                if trace is not None:
                    trace.append((t, j, "att"))
                continue
            lo = v[j - 1] if j > 0 else 0.0
            hi = v[j + 1] if j + 1 < nb else 0.0
            if vj < Q["lp"] * max(lo, hi):
                pend[j] = 0
                if trace is not None:
                    trace.append((t, j, "lp"))
                continue
            if Q["sup"] > 0 and j < Q["sup_bin"]:
                acc = 0.0
                for off in F.SUPPORT_OFFSETS:
                    if j + off < nb and v[j + off] > acc:
                        acc = v[j + off]
                if acc < Q["sup"] * vj:
                    pend[j] = 0
                    if trace is not None:
                        trace.append((t, j, "sup"))
                    continue
            if Q["harm_age"] is not None:
                explained = False
                h = Q["hhi"]
                hmin = Q["harm_age"]
                for i in range(len(OFFS)):
                    off = OFFS[i]
                    for d in (-1, 0, 1):
                        k = j - off - d
                        if k < 0 or k >= j or not active[k]:
                            continue
                        a = age[k]
                        if hmin >= 0 and a < hmin:
                            continue
                        if a >= R.shape[2]:
                            a = R.shape[2] - 1
                        if pj <= h * R[k, i, a] * p[k]:
                            explained = True
                            if trace is not None:
                                trace.append((t, j, "harm", k, int(a),
                                              round(float(pj / (p[k] + 1e-30)), 4),
                                              round(float(R[k, i, a]), 4)))
                            break
                    if explained:
                        break
                if explained:
                    pend[j] = 0
                    continue
            pend[j] += 1
            if pend[j] < n_pend:
                continue
            active[j] = True
            age[j] = 0
            runpeak[j] = pj
            dec[j] = Q["dec_init"]
            pend[j] = 0
            out[t, j] = 1.0
            if trace is not None:
                trace.append((t, j, "on"))
        prev_v[:] = v
    return out


def eval_chords(P, data=None):
    if data is None:
        data = tune.get_data()
    fn_cols = fp_cols = 0
    cell_err = 0
    cell_tot = 0
    per = []
    for nm in sorted(data["chords"]):
        s, g = data["chords"][nm]
        pr = run(s, P)
        gtcols = [j for j in range(84) if g[:, j].sum() > 0]
        prcols = [j for j in range(84) if pr[:, j].sum() > 0]
        fn_cols += len([j for j in gtcols if j not in prcols])
        fp_cols += len([j for j in prcols if j not in gtcols])
        for j in gtcols:
            cell_err += int((pr[:, j] != g[:, j]).sum())
            cell_tot += g.shape[0]
        per.append((nm, len(gtcols), len([j for j in gtcols if j in prcols]),
                    len([j for j in prcols if j not in gtcols]),
                    int(sum((pr[:, j] != g[:, j]).sum() for j in gtcols))))
    return fn_cols, fp_cols, cell_err, cell_tot, per


if __name__ == "__main__":
    base = dict(F.PARAMS)
    base.update({"lp": 1.3, "rel": 0.85, "min_bin": 12})
    for n_pend in (1, 2, 3):
        for sup, sb in ((0.0, 45), (0.10, 45), (0.15, 45)):
            for harm_age in (-1, 0, 4, 8):
                P = dict(base)
                P.update({"n_pend": n_pend, "sup": sup, "sup_bin": sb,
                          "harm_age": harm_age, "hhi": 8.0})
                fn, fp, ce, ct, per = eval_chords(P)
                print("np=%d sup=%.2f ha=%-2d  FNcols=%2d FPcols=%2d cellerr=%4d/%d (%.3f)"
                      % (n_pend, sup, harm_age, fn, fp, ce, ct, 1 - ce / ct))
