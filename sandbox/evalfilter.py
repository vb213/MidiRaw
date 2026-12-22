"""Development harness: run the filter on all benchmark files and report where
errors occur. Mirrors benchmark.py's accuracy but adds per-file / per-column
diagnostics. Not used by the benchmark itself.
"""
import os
import sys

import numpy as np

CACHE = "_dataset_cache.npz"


def load_dataset():
    if os.path.exists(CACHE):
        return load_cache()
    arrays = {}
    for folder in ("singlenotes", "chords"):
        for fname in sorted(os.listdir(f"spectrograms/{folder}")):
            name = fname[:-4]
            s = np.loadtxt(f"spectrograms/{folder}/{fname}")
            g = np.loadtxt(f"groundtruths/{folder}/{fname}")
            arrays[f"{folder}/{name}_s"] = s
            arrays[f"{folder}/{name}_g"] = g
    np.savez_compressed(CACHE, **arrays)
    return load_cache()


def load_cache():
    d = np.load(CACHE)
    parts = {"singlenotes": {}, "chords": {}}
    for key in d.files:
        path, kind = key.rsplit("_", 1)
        folder, name = path.split("/", 1)
        parts[folder].setdefault(name, {})[kind] = d[key]
    return {folder: {n: (p["s"], p["g"]) for n, p in files.items()}
            for folder, files in parts.items()}


def goodness(pred, gt):
    """Same rules as benchmark.goodness."""
    c = 0
    equal = 0
    for i in range(gt.shape[1]):
        if np.count_nonzero(gt[:, i]) == 0 and np.count_nonzero(pred[:, i]) > 0:
            return 0.0
        elif np.count_nonzero(gt[:, i]) > 0:
            equal += np.count_nonzero(gt[:, i] == pred[:, i])
            c += 1
    return equal / (c * pred.shape[0])


def _runs(col):
    col = np.asarray(col).astype(int)
    d = np.diff(np.concatenate([[0], col, [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def evaluate(filter_fn, data=None, verbose=True, names=None, folder_filter=None):
    if data is None:
        data = load_cache()
    from utils import index_to_notename

    results = {}
    for folder in ("singlenotes", "chords"):
        if folder_filter and folder != folder_filter:
            continue
        accs = []
        total_err = 0
        for name in sorted(data[folder]):
            if names and name not in names:
                continue
            s, g = data[folder][name]
            pred = filter_fn(s)
            pred = np.asarray(pred)
            acc = goodness(pred, g)
            accs.append(acc)
            errs = int(np.count_nonzero(pred != g))
            total_err += errs
            results[(folder, name)] = (acc, errs, pred, g)
            if verbose:
                bad = []
                for b in range(g.shape[1]):
                    if g[:, b].sum() == 0:
                        if pred[:, b].sum() > 0:
                            bad.append(f"FP zero-col {index_to_notename(b)}({b}) "
                                       f"runs={_runs(pred[:, b])}")
                    else:
                        gr = _runs(g[:, b])
                        pr = _runs(pred[:, b])
                        if gr != pr:
                            bad.append(f"{index_to_notename(b)}({b}) gt={gr} pred={pr}")
                flag = "OK " if acc >= 0.99 else "BAD"
                print(f"{flag} {folder}/{name:20s} acc={acc:.5f} err={errs:4d}")
                for line in bad:
                    print("      ", line)
        avg = float(np.mean(accs))
        print(f"== {folder}: avg accuracy {avg:.5f}  (>0.99: {avg > 0.99})  files={len(accs)}")
        results[folder + "_avg"] = avg
    return results


if __name__ == "__main__":
    import importlib

    if not os.path.exists(CACHE):
        data = load_dataset()
    else:
        data = load_cache()
    import filter as filt

    importlib.reload(filt)
    names = None
    folder = None
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "-f":
            folder = args[i + 1]
            i += 2
        elif args[i] == "-n":
            names = args[i + 1].split(",")
            i += 2
        else:
            i += 1
    evaluate(filt.filter, data=data, names=names, folder_filter=folder)
