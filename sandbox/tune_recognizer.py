"""Bayesian hyperparameter search (TPE) for OnlineNoteRecognizer.

pip install optuna
python tune_recognizer.py --trials 300

Re-running continues the same study (stored in tuning.db).
"""
import argparse
import json

import numpy as np
import optuna

from filter2 import OnlineNoteRecognizer
from benchmark import quality as qualitiy  # change to the module that holds your function

# Starting points: the current defaults, and a stricter setting
DEFAULTS = dict(
    on_threshold=0.08, off_ratio=0.5, min_fundamental=0.08, sparsity=0.05,
    n_harmonics=16, peak_width=0.7, beta=1e-4, rolloff_low=0.5,
    rolloff_span=4.0, floor_weight=1.0, prominence=8.0, gate=1e-3,
    iterations=15, on_frames=2, off_frames=5)
STRICT = dict(DEFAULTS, on_threshold=0.15, min_fundamental=0.2, n_harmonics=30)


def suggest(trial):
    f, i = trial.suggest_float, trial.suggest_int
    return dict(
        on_threshold=f("on_threshold", 0.01, 0.5, log=True),
        off_ratio=f("off_ratio", 0.2, 1.0),
        min_fundamental=f("min_fundamental", 0.0, 0.6),
        sparsity=f("sparsity", 1e-3, 1.0, log=True),
        n_harmonics=i("n_harmonics", 6, 40),
        peak_width=f("peak_width", 0.3, 2.0),
        beta=f("beta", 1e-6, 1e-3, log=True),
        rolloff_low=f("rolloff_low", 0.0, 1.5),
        rolloff_span=f("rolloff_span", 1.5, 8.0, log=True),
        floor_weight=f("floor_weight", 0.0, 3.0),
        prominence=f("prominence", 1.0, 30.0, log=True),
        gate=f("gate", 1e-5, 1e-1, log=True),
        iterations=i("iterations", 5, 50),
        on_frames=i("on_frames", 1, 5),
        off_frames=i("off_frames", 1, 10))


def to_recognizer_args(p):
    """Turn search-space values into constructor arguments."""
    p = dict(p)
    p["off_threshold"] = p["on_threshold"] * p.pop("off_ratio")
    low, span = p.pop("rolloff_low"), p.pop("rolloff_span")
    # Three timbres; with low=0.5 and span=4 these are 0.5, 1 and 2
    p["rolloffs"] = tuple(float(v) for v in low + np.array([0, span**0.5 - 1, span - 1]) * 0.5)
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=300)
    parser.add_argument("--n-bins", type=int, default=306)
    parser.add_argument("--study", default="notes")
    args = parser.parse_args()

    def objective(trial):
        params = to_recognizer_args(suggest(trial))
        return float(qualitiy(OnlineNoteRecognizer(args.n_bins, **params)))

    study = optuna.create_study(
        study_name=args.study, storage="sqlite:///tuning.db",
        load_if_exists=True, direction="maximize",
        sampler=optuna.samplers.TPESampler(
            multivariate=True, n_startup_trials=40, seed=0))
    if not study.trials:
        study.enqueue_trial(DEFAULTS)
        study.enqueue_trial(STRICT)

    try:
        study.optimize(objective, n_trials=args.trials)
    except KeyboardInterrupt:
        print("stopped early; saving the best result so far")

    best = to_recognizer_args(study.best_params)
    with open("best_params.json", "w") as file:
        json.dump(best, file, indent=2)
    print("best quality:", study.best_value)
    print(json.dumps(best, indent=2))


if __name__ == "__main__":
    main()