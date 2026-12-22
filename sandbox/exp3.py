"""Experiment: causal power-domain own-amplitude estimation with age-dependent
harmonic templates. Prints own-amplitude trajectories for active vs zero cols.
"""
import numpy as np

from templates import build_templates, HARMONIC_OFFSETS

R = build_templates()  # (NB, 9, MAX_AGE)
NB = 84


def emulate(s, lam=0.6, max_age=89):
    T = len(s)
    P = s ** 2
    Q = np.zeros(NB)
    own = np.zeros(NB)          # current own power estimate (smoothed)
    age = np.zeros(NB, dtype=int)
    active = np.zeros(NB, dtype=bool)
    hist_own = np.zeros((T, NB))
    M = 0.0
    for t in range(T):
        Q = lam * Q + (1 - lam) * P[t]
        M = max(M, Q.max())
        new_own = np.zeros(NB)
        for j in range(NB):
            shadow = 0.0
            for hi, off in enumerate(HARMONIC_OFFSETS):
                k = j - off
                if k < 0:
                    continue
                a = min(age[k], max_age)
                shadow += R[k, hi, a] * new_own[k]
            new_own[j] = max(0.0, Q[j] - shadow)
        own = new_own
        hist_own[t] = own
        # update ages
        for j in range(NB):
            thr_on = 0.02 * M
            if active[j]:
                age[j] = min(age[j] + 1, max_age)
            elif own[j] > thr_on:
                active[j] = True
                age[j] = 0
    return hist_own, M


if __name__ == "__main__":
    np.set_printoptions(precision=3, suppress=True, linewidth=280)
    for fname in ["C_all", "C_high", "em_all", "em_high", "dm_all", "am_high_picking"]:
        s = np.loadtxt(f"spectrograms/chords/{fname}.txt")
        g = np.loadtxt(f"groundtruths/chords/{fname}.txt")
        own, M = emulate(s)
        print("=====", fname, "M %.2f" % M)
        act = np.where(g.sum(axis=0) > 0)[0]
        zero = np.where(g.sum(axis=0) == 0)[0]
        for b in act:
            on = np.where(g[:, b] > 0)[0]
            a, z = on[0], on[-1]
            v = own[:, b] / M
            print("  ACT %-4s(%2d) [%3d..%3d] own/M:" % (
                __import__("utils").index_to_notename(int(b)), b, a, z),
                " ".join("%d:%.4f" % (t, v[t]) for t in range(0, len(s), 6)))
        tops = sorted(zero, key=lambda b: -own[:, b].max())[:5]
        for b in tops:
            v = own[:, b] / M
            print("  ZERO %-4s(%2d) max=%.4f:" % (
                __import__("utils").index_to_notename(int(b)), b, v.max()),
                " ".join("%d:%.4f" % (t, v[t]) for t in range(0, len(s), 6)))
