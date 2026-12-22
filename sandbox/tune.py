"""Quick parameter-tuning / error-reporting harness for filter.py."""
import itertools
import os
import sys

import numpy as np

import filter as filt
from evalfilter import load_cache, load_dataset, goodness, CACHE
from utils import index_to_notename


def get_data():
    if not os.path.exists(CACHE):
        load_dataset()
    return load_cache()


def run(data, verbose=True, folder_filter=None):
    accs = {"singlenotes": [], "chords": []}
    tot = {"singlenotes": 0, "chords": 0}
    for folder in ("singlenotes", "chords"):
        if folder_filter and folder != folder_filter:
            continue
        for name in sorted(data[folder]):
            s, g = data[folder][name]
            pred = np.asarray(filt.filter(s))
            acc = goodness(pred, g)
            nerr = int(np.count_nonzero(pred != g))
            accs[folder].append(acc)
            tot[folder] += nerr
            if verbose:
                flag = "OK " if acc >= 0.99 else "BAD"
                print(f"{flag} {folder}/{name:16s} acc={acc:.5f} err={nerr:3d}")
                for b in range(g.shape[1]):
                    if g[:, b].sum() == 0:
                        if pred[:, b].sum() > 0:
                            rr = _runs(pred[:, b])
                            print(f"      FP zero-col {index_to_notename(b)}({b}) runs={rr}")
                    else:
                        gr, pr = _runs(g[:, b]), _runs(pred[:, b])
                        if gr != pr:
                            print(f"      {index_to_notename(b)}({b}) gt={gr} pred={pr}")
    res = {f: float(np.mean(accs[f])) for f in accs if accs[f]}
    if verbose:
        for f in res:
            print(f"== {f}: avg {res[f]:.5f}  errors {tot[f]}")
    return res, tot


def _runs(col):
    col = np.asarray(col).astype(int)
    d = np.diff(np.concatenate([[0], col, [0]]))
    return list(zip(map(int, np.where(d == 1)[0]), map(int, np.where(d == -1)[0] - 1)))


REPORT = "_report.txt"


def detail(data=None, path=REPORT):
    """Write a compact per-file / per-column error report to a text file."""
    if data is None:
        data = get_data()
    lines = []
    for folder in ("singlenotes", "chords"):
        accs = []
        for name in sorted(data[folder]):
            s, g = data[folder][name]
            pred = np.asarray(filt.filter(s))
            acc = goodness(pred, g)
            accs.append(acc)
            lines.append("== %s/%s acc=%.5f err=%d T=%d gtcols=%d" % (
                folder, name, acc, int((pred != g).sum()), g.shape[0],
                int((g.sum(0) > 0).sum())))
            for b in range(g.shape[1]):
                gr, pr = _runs(g[:, b]), _runs(pred[:, b])
                if g[:, b].sum() == 0:
                    if pr:
                        n = int(pred[:, b].sum())
                        lines.append("   FPcol %-4s(%2d) cells=%3d %s" % (
                            index_to_notename(b), b, n, pr[:8]))
                elif gr != pr:
                    lines.append("   %-4s(%2d) gt=%s pred=%s" % (
                        index_to_notename(b), b, gr, pr))
        lines.append("##### %s avg %.5f" % (folder, float(np.mean(accs))))
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


if __name__ == "__main__":
    data = get_data()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "eval"
    if cmd == "eval":
        folder = None
        names = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == "-f":
                folder = args[i + 1]; i += 2
            elif args[i] == "-n":
                names = args[i + 1].split(","); i += 2
            else:
                i += 1
        if names:
            data = {f: {n: v for n, v in data[f].items() if n in names} for f in data}
        run(data, verbose=True, folder_filter=folder)
    elif cmd == "set":
        # python tune.py set lvl=0.05 att=3.0 ...  -> eval with overrides
        for kv in sys.argv[2:]:
            k, v = kv.split("=")
            filt.PARAMS[k] = float(v)
        print("PARAMS:", filt.PARAMS)
        run(data, verbose=True)
    elif cmd == "detail":
        print("wrote", detail(data))
    elif cmd == "sweep":
        # python tune.py sweep key=v1,v2,v3
        key, vals = sys.argv[2].split("=")
        base = dict(filt.PARAMS)
        for v in vals.split(","):
            filt.PARAMS.clear(); filt.PARAMS.update(base)
            filt.PARAMS[key] = float(v)
            res, tot = run(data, verbose=False)
            print(f"{key}={v}: singlenotes={res.get('singlenotes',0):.5f} ({tot.get('singlenotes',0)})  "
                  f"chords={res.get('chords',0):.5f} ({tot.get('chords',0)})")
        filt.PARAMS.clear(); filt.PARAMS.update(base)
