"""Diagnostics: feature table for every candidate onset event.

Replays the onset gates of filter.py frame by frame and records, for every
(t, j) that passes the basic gates (lvl/att/lp), a feature row together with
its ground-truth label.  Used to pick gate thresholds against the data.
"""
import numpy as np

import filter as F
from utils import index_to_notename

CAND = []
HGH = 84


def run(s, g, folder, name):
    T, nb = s.shape
    P = F.PARAMS
    lvl, att, lp = P["lvl"], P["att"], P["lp"]
    prev_v = np.zeros(nb)
    gm = 0.0
    for t in range(T):
        v = s[t]
        p = v * v
        fm = float(p.max())
        gm = max(gm, fm)
        gmv = np.sqrt(gm)
        for j in range(nb):
            vj = v[j]
            if vj <= 0.0 or vj < lvl * gmv or t == 0:
                continue
            if p[j] < att * prev_v[j] * prev_v[j]:
                continue
            lo = v[j - 1] if j > 0 else 0.0
            hi = v[j + 1] if j + 1 < nb else 0.0
            if vj < lp * max(lo, hi):
                continue
            sup = 0.0
            for off in F.SUPPORT_OFFSETS:
                if j + off < nb:
                    sup = max(sup, v[j + off])
            c2 = max(v[j - 2] if j > 1 else 0.0, v[j + 2] if j + 2 < nb else 0.0)
            c4 = max(v[j - 4] if j > 3 else 0.0, v[j + 4] if j + 4 < nb else 0.0)
            nbl = int((v >= 0.25 * fm).sum())
            CAND.append((folder, name, t, j,
                         round(vj / np.sqrt(fm + 1e-30), 4),   # rel frame max
                         round(vj / gmv, 4),                   # rel running max
                         round(sup / vj, 4),                   # comb support
                         round(vj / max(c2, 1e-30), 2),        # crest +-2
                         round(vj / max(c4, 1e-30), 2),        # crest +-4
                         nbl,                                  # loud-bin count
                         int(g[t, j] > 0),                     # label
                         int(g[max(0, t - 1), j] > 0),         # was active
                         int(g[t:t + 3, j].sum() > 0)))        # soon active
        prev_v[:] = v


if __name__ == "__main__":
    import tune
    data = tune.get_data()
    for folder in ("singlenotes", "chords"):
        for name in sorted(data[folder]):
            s, g = data[folder][name]
            run(s, g, folder, name)
    with open("_cand.tsv", "w") as fh:
        fh.write("folder\tname\tt\tj\tnote\trelmax\trelgm\tsup\tc2\tc4\tnbl"
                 "\tlabel\twas\tsoon\n")
        for c in CAND:
            fh.write("%s\t%s\t%d\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%d\t%d\t%d\n"
                     % (c[0], c[1], c[2], c[3], index_to_notename(c[3]),
                        *c[4:]))
    print("candidates:", len(CAND))
