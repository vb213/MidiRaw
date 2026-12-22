"""Scratch: parameter search over the chord benchmark score.

Objective = benchmark.goodness() averaged over the chord files (the same
quantity benchmark.py reports), plus the singlenote average.
"""
import itertools
import sys

import numpy as np

import _proto
import filter as F
import tune

DATA = tune.get_data()
CH = sorted(DATA["chords"])
SN = sorted(DATA["singlenotes"])

BASE = dict(F.PARAMS)
BASE.update({"lp": 1.3, "rel": 0.85, "min_bin": 12})


def make(**kw):
    P = dict(BASE)
    P.update({"n_pend": 1, "harm_age": None, "sup": 0.0, "sup_bin": 45,
              "hhi": 8.0, "lvl": 0.06, "relmax": 0.2, "att": 2.0})
    P.update(kw)
    return P


def evaluate(P, which=CH, folder="chords"):
    accs = []
    fp_files = 0
    fn = fp = 0
    for nm in which:
        s, g = DATA[folder][nm]
        pr = _proto.run(s, P)
        accs.append(tune.goodness(pr, g))
        gt = [j for j in range(84) if g[:, j].sum() > 0]
        pc = [j for j in range(84) if pr[:, j].sum() > 0]
        nfp = len([j for j in pc if j not in gt])
        fn += len([j for j in gt if j not in pc])
        fp += nfp
        if nfp:
            fp_files += 1
    return float(np.mean(accs)), fn, fp, fp_files


def sn_err(P):
    tot = 0
    for nm in SN:
        s, g = DATA["singlenotes"][nm]
        tot += int((_proto.run(s, P) != g).sum())
    return tot


def full(P):
    """(chord score, chord FN, chord FP, chord fp-files, singlenote cells)."""
    sc, fn, fp, fpf = evaluate(P)
    return sc, fn, fp, fpf, sn_err(P)


def coord_search(P0, keys, rounds=3, verbose=True):
    best = dict(P0)
    b = full(best)
    if verbose:
        print("start", round(b[0], 4), b[1:], flush=True)
    for _ in range(rounds):
        improved = False
        for k in keys:
            for v in keys[k]:
                P = dict(best)
                P[k] = v
                r = full(P)
                # chord score first, then keep singlenotes under budget
                better = (r[0] > b[0] + 1e-9 and r[4] <= 24) or \
                         (abs(r[0] - b[0]) <= 1e-9 and r[4] < b[4])
                if better and r[0] >= b[0] - 1e-9:
                    best, b = P, r
                    improved = True
                    if verbose:
                        print("  %s=%s -> %.4f FN=%d FP=%d fpf=%d sn=%d"
                              % (k, v, r[0], r[1], r[2], r[3], r[4]), flush=True)
        if not improved:
            break
    return best, b


if __name__ == "__main__":
    import time
    keys = dict(
        relmax=(0.20, 0.10, 0.05, 0.02, 0.01, 0.005),
        lvl=(0.06, 0.03, 0.015, 0.008),
        lp=(1.0, 1.1, 1.25, 1.4, 1.6, 1.9),
        sup=(0.0, 0.1, 0.2, 0.3, 0.45),
        sup_bin=(35, 45, 55, 65),
        hhi=(0.5, 1.0, 2.0, 4.0, 8.0, 16.0),
        harm_age=(-1, 0, 2, 4, 8),
        att=(1.1, 1.5, 2.0, 3.0, 5.0),
        n_pend=(1, 2),
        rel=(0.75, 0.85, 0.9),
        floor=(0.004, 0.008, 0.012),
    )
    P0 = make(n_pend=1, harm_age=-1, sup=0.2, sup_bin=55, hhi=8.0, lvl=0.06,
              relmax=0.20, lp=1.25, att=2.0, rel=0.85, floor=0.008)
    t0 = time.time()
    best, b = coord_search(P0, keys, rounds=4)
    print("final %.4f FN=%d FP=%d fpf=%d sn=%d  (%.1fs)"
          % (b[0], b[1], b[2], b[3], b[4], time.time() - t0))
    print({k: best[k] for k in keys})
    sys.stdout.flush()
    for nm in CH:
        s, g = DATA["chords"][nm]
        pr = _proto.run(s, best)
        gt = [j for j in range(84) if g[:, j].sum() > 0]
        pc = [j for j in range(84) if pr[:, j].sum() > 0]
        print("%-16s acc=%.4f miss=%s extra=%s" % (
            nm, tune.goodness(pr, g), [j for j in gt if j not in pc],
            [j for j in pc if j not in gt]))
        for j in gt:
            if tune._runs(pr[:, j]) != tune._runs(g[:, j]):
                print("        %2d gt=%s pred=%s" % (j, tune._runs(g[:, j]),
                                                     tune._runs(pr[:, j])))
