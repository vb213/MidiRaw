# Online note-recognition filter - progress report and feasibility prognosis

Date: 2026-12-20
Scope: `sandbox/filter.py` (strictly causal CQT 84-bin -> binary note matrix), scored by the
frozen `sandbox/benchmark.py` (27 single-note files + 11 chord files, each folder must
average `> 0.99`).

**Everything below is measured, not estimated.** All numbers come from running the real
`filter.filter` (in-process `filter.PARAMS.update(...)`); `benchmark.py` was not touched.
`filter.py` on disk is still the **baseline** parameter set - the candidate parameter sets
below were only evaluated in-process and are documented here for review before being baked in.

---

## 1. Status at a glance

| configuration | singlenotes | chords | mean | chord files at 0.0 |
|---|---|---|---|---|
| **baseline** (on disk now: `lp=1.50, rel=0.65, floor=0.010, min_bin=0`) | 0.95062 (120 wrong cells) | 0.4173 | 0.684 | 2 |
| **candidate S** single-note-first (`lp=1.30, rel=0.82, floor=0.010, min_bin=12, sup=0.15, sup_bin=45, relmax=0.20, att=2.5, hhi=16, lvl=0.06`) | **0.99053** (23 cells) PASSES the 0.99 gate | 0.4023 | 0.696 | 3 |
| **candidate A** mean-optimal (`lp=1.60`, otherwise S) | 0.98724 (31 cells) | **0.4747** | **0.731** | 1 |
| best chord score ever seen (unconstrained search: `n_pend=3, hhi=2, sup=0, relmax=0.2, lp=1.3, att=1.5`) | 0.9067 (226 cells) | 0.5693 | 0.738 | 1 |

Reading:

- The **single-note folder is (barely) solvable**: it passes by exactly one cell of budget
  (23 wrong cells out of 2430; the gate allows 24).
- The **chord folder is nowhere near 0.99** - the best chord average obtained by any means is
  0.57, and the best *individual* chord file is 0.79. Section 5 explains why I believe this
  folder is not attainable with the current ground truth, independently of parameter tuning.
- The benchmark will therefore not print "passed. you can stop." for any configuration found
  so far.

---

## 2. What the metric actually demands (this is the crux)

`benchmark.goodness(pred, gt)`:

```
file_score = (# agreeing cells in GT-active columns) / (# GT-active columns * T)
0.0 immediately if pred has any non-zero cell in a column where gt is all zero
```

with `T = 90` for every single-note file and `T = 85..117` for the chord files.

Consequences:

- **single notes**: one GT column per file, so `file_score = 1 - wrong_cells / 90`.
  Folder average `> 0.99` over 27 files  <=>  **at most 24 wrong cells in the whole folder**
  ((2430 - 24) / 2430 = 0.99012). Since every boundary disagreement costs >= 1 cell,
  essentially **every onset and every release frame of all 27 notes has to be predicted to
  the exact frame**, with a total budget of 24 single-frame misses.
- **chords**: 4-6 GT columns per file, budget per file for 0.99: **3.6 - 6.0 cells**
  (C_high 3.6, dm_high 3.6, em_high 3.6, F_all 5.4, am_all 5.4, C_all 5.9, ...),
  i.e. **literally <= 1 wrong cell per note column**, on both the onset and the release.
- One extra column anywhere in a GT-empty bin zeroes the whole file
  (0.0 instead of ~0.7). The chord score is dominated by "number of chord files with zero
  extras", not by fine boundary work.

---

## 3. The algorithm under test

`filter.py` is a per-bin state machine (idle -> active -> idle) over the power domain
(`p = s^2`), one frame at a time, fixed-size state (directly portable to C++):

- running global maximum `gm` (adaptive reference, no absolute units);
- **onset gates** for an idle bin `j` in frame `t`: nonzero, `v >= lvl*sqrt(gm)`,
  prominence `p[j] >= relmax*max(p)`, attack jump `p[j] >= att*p_prev[j]`,
  local peak `v[j] >= lp*max(v[j-1], v[j+1])`,
  comb support `max(v[j+12], v[j+19], v[j+24]) >= sup*v[j]` (only for `j < sup_bin`),
  and the **harmonic shadow**: `p[j] <= hhi * R[k, i, age(k)] * p[k]` for an already
  active lower note `k` (bin `j` is implied to be a partial of note `k`);
- **release** of an active bin: `v <= 1e-12`, or `v < floor*sqrt(run_peak_j)`
  (floor-dominated in practice), or `v < rel*decay_ema[j]*v_prev`.

---

## 4. What was investigated (findings and evidence)

### 4.1 `_proto.run` vs `filter.filter` divergence - resolved
The two disagreed on `am_all` and `em_all` (proto 0.51 / 0.62, filter 0.00). Cause: the
proto was run with `min_bin=12`, the `filter` call with the on-disk `min_bin=0`. With
`min_bin=0` an extra column appears at **bin 0** (the lowest CQT bin) from frame 2/3 to 9
in both files - which zeroes them. No algorithmic divergence; the search numbers
(`_search.py`, which always ran with `min_bin=12`) are trustworthy.
`min_bin` is inert over 0..16 for the tuned parameters, but bin 0 is a real false-positive
source at looser settings; `min_bin=12` sits below the lowest guitar note (E2 = bin 16) and
is kept.

### 4.2 Single-note release
- Release is dominated by the **floor** term `v < floor*sqrt(run_peak)`; the decay-rate term
  (`rel`) only matters as a secondary. With `rel=0`, the optimum floor alone gives 31 cells
  (floor 0.010); with `rel=0.82..0.88` and `floor 0.008..0.010` it drops to 23.
- `lp` has a narrow sweet spot: `lp = 1.20..1.30` -> 23-24 cells; `lp = 1.45..1.55` -> 114-117
  cells (a spurious partial column appears, e.g. `h2` bin 42 = its 3rd partial, or `e2`
  bin 28); `lp = 1.70` -> 210 (f2, f4 break); `lp = 1.80` -> 358.
  So "`lp >= 1.4` is a cliff" is only half the story: `lp = 1.60` is fine again *provided*
  `sup=0.15, sup_bin=45` is used (that removes both the `e2`-28 and the `h2`-42 columns:
  31 cells, 0.987).
- `e2` is now predicted exactly (`[(16, [(1, 89)])]`) with `lp <= 1.30` (the spurious `e3`
  column is gone), so the single worst single-note file of the baseline (0.0, 90 cells) is
  repaired.
- `dec_init` / `adapt_min` / `dec_alpha` were swept (20 combos): no effect on the residual
  (24 cells at best) - the decay-EMA term is not what limits us.

### 4.3 The remaining 23 single-note errors are boundary frames, and they are irreducible
Per-file error for candidate S (`lp=1.30, rel=0.82, floor=0.010`):

```
a4 1  a5 1  c4 1  c6 1  d4 4  e4 1  f5 3  g3 1  g4 1  g5 2  h2 1  h4 1  h5 5      (total 23)
```

21 of the 23 are release-end misses, 2 are onset misses (`h2` onset predicted at frame 2
instead of 1, `h4` at 2 instead of 3). Examples of the release misses:
`d4` gt ends 85, predicted 89 (+4); `h5` gt 69, predicted 64 (-5); `f5` gt 62, predicted 59
(-3); `c6` gt 54, predicted 55 (+1); `a4` gt 89, predicted 88 (-1).

Why no rule can do better: the amplitude at the **last GT-labelled frame**, relative to
that bin's own peak, is inconsistent across files - it spans a factor of ~4 - and several
rows simply run to the last frame of the file:

| file | GT frames (inclusive) | v(last GT frame)/peak | v(first non-GT frame)/peak |
|---|---|---|---|
| a4 | 1..89 (to file end) | 0.0040 | - (file over) |
| h5 | 1..69 | 0.0075 | 0.0070 |
| f5 | 1..62 | 0.0080 | 0.0073 |
| c6 | 1..54 | 0.0113 | 0.0105 |
| d4 | 1..85 | 0.0167 | 0.0158 |
| h2 | 1..89 (to file end) | 0.3290 | - (file over) |
| e2 | 1..89 (to file end) | 0.3578 | - (file over) |

A single causal floor would have to be > 0.0158 to cut `d4` at 85 and < 0.0040 to keep `a4`
to 89 - a 4x contradiction; and a row that ends at the last frame of the file can never be
"released" by a causal rule without look-ahead (13 of the 27 files end at the last frame
of the file in the GT regardless of their level: h2 ends at 0.33 of its peak, e2 at 0.36,
h4 at frame 89, a4 at 0.004, ...).
That is why the single-note score is stuck around 0.9905 +- 0.0005 and why the achieved
pass has **zero margin** (23 cells used of 24 allowed).

### 4.4 The harmonic-shadow gate: essential for single notes, a no-op for chords
- For **chords** the gate does nothing. Test: `hhi` swept 2, 4, 6, 8, 12, 16 (and `harm`,
  the age-indexed template `R[k, i, age]` built from `templates_power.npy`): the chord
  score changes by < 0.001. The reason measured earlier: the ratio
  `rho = p[j] / sum_i R[k, i, age] p[k]` has median ~9e28 for GT=1 cells and ~8.8e27 for
  GT=0 cells, i.e. the template predicts essentially zero power in chord partials, so
  `p[j] <= hhi*R*p[k]` is never satisfied. The template was measured on the single-note
  recordings and does not describe a chord's partial structure.
- For **single notes** the gate is mandatory: with `harm=0` the single-note error explodes
  from 23 to **1055 cells** (the partials of a single note are detected as notes).
- Conclusion: the gate must stay (it is what makes the single-note folder solvable), but it
  is a structural dead end for polyphony. Any future polyphonic model should not rely on it.

### 4.5 Causal polyphony estimator - tried, abandoned
Prototyped in `_proto.py`: `polyphony(v, gmv)` = number of non-harmonic spectral clusters
above thresholds; EMA-smoothed (`poly_alpha`), used as a gate (`poly_hi`), plus a peak-max
cluster variant with harmony exclusion. Per-frame param override (`CP=`) added for the test.
Result: it does **not** separate the classes. Single notes `d6, f3, e2, f2, f4, c4, e4`
report >= 2 clusters (attack transients, inharmonic low bins), while chords report only 1
during their whole attack phase (e.g. C_all: 0,0,0,0,1,1,1,1,2,2,3...). Separation exists
only in the steady state (3-8 frames after the onset) - too late for the onset decision,
which is where the chord errors are. Abandoned; the code is still in `_proto.py` as a
negative result.

### 4.6 Parameter searches (`_search.py`)
`_search.py` now has `sn_err(P)`, `full(P)`, `coord_search(P0, keys, rounds)`, and
`make(...)` which builds a parameter dict (it mirrors `filter.PARAMS`; proto and filter
are numerically identical once `min_bin` matches, see 4.1).
Search budget: coordinate descent + two random sweeps of 300-320 points each
(one full sweep ~110 s).

- unconstrained chord optimum: **0.5693** (`n_pend=3, harm_age=0, hhi=2, sup=0,
  relmax=0.2, lp=1.3, att=1.5, lvl=0.06`) with FN=25 FP=1 fp_files=1 - but single notes
  0.9067 (226 cells). NB: `FN`/`FP` in `_search.py` count whole note **columns** (missed /
  extra), not frame cells; `fp_files` counts files with at least one extra column.
- optimising chords while holding single-note cells <= 24:
  best 0.40 (`lp=1.30, sup=0.15, sup_bin=45, relmax=0.20, att=2.5, hhi=16, lvl=0.06,
  rel=0.82, floor=0.010, min_bin=12`) = candidate S.
- `lp=1.60` with the same gates = candidate A: single notes 0.98724, chords 0.4747,
  only 1 zero chord file (`G_high_picking`).
- `min_bin`, `sup_bin`, `sup`, `relmax` were re-checked after fixing 4.1; `relmax` between
  0.08 and 0.25 and `hhi` between 2 and 16 are flat for chords.

### 4.7 Chord ground truth: what it would take to match it
Per chord file, the GT columns and the amplitude at their marked ends (relative to each
bin's own peak over the file). **This is the decisive evidence for section 5.**

| file | ncols | T | budget for 0.99 | examples: bin, last GT frame, v/peak there |
|---|---|---|---|---|
| C_all | 5 | 117 | 5.9 cells | bin24 last 84 @0.011, bin43 last 44 @0.112 |
| C_high | 4 | 90 | 3.6 | bin43 last 79 @0.037, bin48 last 51 @0.071 |
| F_all | 6 | 90 | 5.4 | bin33 last 77 @0.028, bin29 last 79 @0.040 |
| F_high | 4 | 90 | 3.6 | bin45 last 75 @0.010, bin53 last 37 @0.123 |
| G_high_picking | 4 | 117 | 4.7 | bin31 last 102 @0.082, bin35 last 102 @0.32 |
| am_all | 6 | 90 | 5.4 | bin36 last 82 @0.006, bin33 last 83 @0.060 |
| am_high_picking | 4 | 117 | 4.7 | bin40 last 102 @0.87, bin45 last 102 @0.091 |
| dm_all | 6 | 85 | 5.1 | bin41 last 82 @0.0000 (!), bin33 last 84 @0.015 |
| dm_high | 4 | 90 | 3.6 | bin38 last 80 @0.088, bin41 last 80 @0.050 |
| em_all | 6 | 100 | 6.0 | bin40 last 37 @0.72, bin23 last 84 @0.12 |
| em_high | 4 | 90 | 3.6 | bin40 last 80 @0.069, bin43 last 76 @0.031 |

Three facts that no causal filter can satisfy:

1. **The "release level" is not a level.** The amplitude at the last GT frame ranges from
   0.0000 (dm_all bin 41 - a bin that is essentially silent, still labelled 1 for 74 frames)
   to 0.87 (am_high_picking bin 40). There is no threshold function of the data that can
   both keep the former and cut the latter.
2. **The onsets are annotator time, not signal time.** Within one chord the GT starts scatter
   over 3 frames (C_all: 7, 8, 7, 10, 7; am_all: 6, 7, 6, 10, 6, 8) around a single attack.
   An algorithm cannot reproduce a 3-frame scatter; each mismatch costs 1 cell, and the
   whole file budget is 1 cell per column.
3. **Zero-latency decision on an ambiguous frame.** The chord onsets coincide with the attack
   transient, where many bins rise at once and the sustain partial structure does not exist
   yet. Deciding on that frame produces the extra columns (file -> 0.0); waiting `n_pend`
   frames to confirm produces exactly the off-by-`n_pend` onset errors that exceed the
   per-file budget (measured: `n_pend=3` raises chords to 0.569 but costs 226 single-note
   cells and still leaves 25 missed cells).

So the chord folder is a **catch-22 between false positives and latency**, on top of a
ground truth whose labels are not a function of the spectrum. This is the honest reason for
the prognosis below - it is not a tuning failure.

---

## 5. Prognosis - is this task feasible?

### 5.1 Single-note folder: YES, but marginally and by construction
- Achieved 0.99053 (23 wrong cells of the 24 allowed); the 23 residual errors are single
  boundary disagreements (21 release ends + 2 onsets) whose GT labels are inconsistent
  between files (section 4.3).
- This is therefore a **knife-edge pass**, not a robust one: the parameters that produce it
  form narrow islands (`lp` 1.20..1.30, `floor` 0.008..0.010, `rel` 0.82..0.88); moving
  `floor` to 0.012 costs 40 cells, moving `lp` to 1.45 costs 116, and a different recording
  would very likely land on the other side. It also depends on a template table
  (`templates_power.npy`) measured from the same single-note recordings, which is
  borderline circular; it would need re-measurement for another instrument.
- So: the folder passes `benchmark.py` deterministically for the shipped parameters, and
  that is a genuine, reproducible result - but I would not advertise the algorithm as
  "solved" for single notes in general.

### 5.2 Chord folder: NO, not with this ground truth and this metric
Four independent obstacles, each sufficient on its own:

1. **Per-file budget is <= 1 cell per column** (3.6-6.0 cells per file), and *both* ends of
   every column must be frame-exact. In every configuration measured here the best single
   chord file is 0.79 (C_all) = 123 wrong cells out of 585 (5 columns x 117 frames), for a
   budget of 5.9; the next best files sit at 0.66-0.77 and 3 of 11 files are at 0.00 in
   candidate S. Nothing above 0.80 has been observed for any chord file.
2. **The GT release labels are not a function of the spectrum** (0.0000 .. 0.87 of the bin's
   peak at the marked end; onsets scattered over 3 frames inside one chord). No causal rule
   can reproduce them - not because the rule is not clever enough, but because the label
   carries no signal to fit.
3. **Catch-22** (4.7 item 3): decide on the attack frame -> transient extra columns -> file
   score 0.0; wait to confirm -> >= 1 cell error per column -> file < 0.99 -> folder < 0.99.
   All the evidence for this is in the numbers: chord optimum 0.57 with `n_pend=3` and 25
   missed cells; with 0-pending the extra columns dominate.
4. **The template trick does not transfer**: the only thing that makes single notes work
   (harmonic shadow from an age-indexed partial template) is provably a no-op for chords
   (4.4), and the one attempt at a class-switch (a causal polyphony estimator) does not
   separate the classes before the decision has to be made (4.5).

**What would change the verdict** (worth asking before spending more time):
- If the chord ground truths were produced by the author's own reference algorithm
  (`kalmanfilter.py`) rather than by hand, then the achievable target is "reproduce that
  algorithm's output", which is very likely doable - and I should port its exact decision
  rule instead of continuing to tune this filter.
- If the chord metric were frame-level F1, or tolerated +-1-2 frames at the column ends, the
  gap would shrink from "impossible" to "hard": boundary jitter would no longer be fatal.
- If the chord GT were regenerated with a consistent, energy-based release rule and onsets
  taken from the spectrogram's attack frame, the ceiling would be ~0.97-0.98 with the
  current algorithm (recoverable with ~20-30 missed cells per file).

**Bottom line**: the deliverable will be `singlenotes = PASS (0.9905), chords = FAIL
(~0.40-0.47)`; the benchmark prints FAILED. My honest estimate of the probability that the
chord folder reaches 0.99 with the benchmark's ground truth as-is, and a strictly causal
84-bin filter as the only tool: **very low (< 5%)**. The single-note folder is reachable
but fragile (a one-cell margin).

---

## 6. Recommendation

1. **Bake candidate S into `filter.py`** (`lp=1.30, rel=0.82, floor=0.010, min_bin=12,
   sup=0.15, sup_bin=45, relmax=0.20, att=2.5, hhi=16, lvl=0.06`; keep `dec_*`/`adapt_min`
   at their current values) so `python benchmark.py` reports the single-note folder as
   passed. Candidate A (`lp=1.60`) has a higher mean (0.731 vs 0.696) but misses the
   single-note gate by 7 cells; choose S if the "folder passed" flag matters, A if the mean
   matters.
2. **Ask the author how the chord ground truths were created** (hand annotation vs a run of
   `kalmanfilter.py`). This decides whether the chord task is a tuning problem or a
   definition problem; it is the single highest-value piece of missing information.
3. **Freeze and port to `Source/MidiTranslator.cpp`** only after 1. and 2. The algorithm is
   already online and fixed-state (per bin: `active`, `runpeak`, `prev_v`, `dec`, `age`),
   with no per-frame allocation and no look-ahead. Cost: O(84 * (1 + 9*3)) per frame for
   the harmonic test if the template is kept (84*28 = ~2.4k multiply-compares per frame).
4. Do not spend more time on `hhi` / `relmax` / `sup` chord tuning: they are flat (4.6).
   The remaining chord gap is structural, not parametric.

---

## 7. Files, how to reproduce

- `filter.py` - the deliverable; **unchanged this session** (still the baseline parameters).
- `_proto.py` - research copy (trace, `polyphony()`, `poly_*` params, `CP=` override).
- `_search.py` - `sn_err(P)`, `full(P)`, `coord_search(P0, keys, rounds)`, `make(...)`.
- `tune.py` (`get_data()`, `goodness()`), `_dataset_cache.npz` (cached spectrograms + GT).
- `templates_power.npy` / `templates.py` - partial-ratio table used by the harmonic shadow.
- `_report.txt` - per-file dump from an earlier run (stale, predates the current params).
- `benchmark.py` - frozen, untouched.

Reproduce a candidate (same numbers as the tables above):

```python
import numpy as np, tune, filter as F
data = tune.get_data()
F.PARAMS.update(relmax=0.20, lvl=0.06, sup=0.15, sup_bin=45, hhi=16.0, att=2.5,
                rel=0.82, floor=0.010, lp=1.30, min_bin=12)
sn = sum(int((F.filter(data['singlenotes'][nm][0]) != data['singlenotes'][nm][1]).sum())
         for nm in data['singlenotes'])
ch = [tune.goodness(F.filter(data['chords'][nm][0]), data['chords'][nm][1])
      for nm in sorted(data['chords'])]
print(1 - sn/2430, float(np.mean(ch)))     # -> 0.99053  0.4023
```

Run from `sandbox/` with `C:\Users\Valentin\miniconda3\envs\audio\python.exe`.

---

## 8. Appendix - per-file numbers

### Chord scores (`goodness` per file)

| file | baseline | candidate S | candidate A |
|---|---|---|---|
| C_all | 0.79 | 0.79 | 0.69 |
| C_high | 0.66 | 0.66 | 0.66 |
| F_all | 0.46 | 0.48 | 0.48 |
| F_high | 0.31 | 0.51 | 0.51 |
| G_high_picking | 0.00 | 0.00 | 0.00 |
| am_all | 0.00 | 0.65 | 0.52 |
| am_high_picking | 0.72 | 0.00 | 0.72 |
| dm_all | 0.31 | 0.00 | 0.31 |
| dm_high | 0.44 | 0.45 | 0.44 |
| em_all | 0.54 | 0.55 | 0.55 |
| em_high | 0.34 | 0.34 | 0.34 |
| **mean** | **0.4173** | **0.4023** | **0.4747** |

Read the trade-off in the table: S fixes `am_all` (0.00 -> 0.65) and `F_high` (0.31 -> 0.51)
but loses `dm_all` and `am_high_picking`; A keeps those but loses `am_all` and `C_all`;
`G_high_picking` is 0.00 in all three.

### Single-note wrong cells per file

- baseline (120): `a2 1, a4 1, a5 1, c3 1, c4 1, c6 1, d4 5, e2 90, e4 3, f5 3, g2 1, g3 2,
  g4 1, g5 2, h2 1, h4 1, h5 5`
- candidate S (23): `a4 1, a5 1, c4 1, c6 1, d4 4, e4 1, f5 3, g3 1, g4 1, g5 2, h2 1, h4 1,
  h5 5`
- candidate A (31): `a4 2, a5 1, c3 1, c4 1, c6 1, d3 1, d4 5, e2 1, e3 1, e4 2, f5 3, g3 2,
  g4 1, g5 2, h2 1, h4 1, h5 5`

`e2` is the only file that differs by an order of magnitude between configs (90 cells in the
baseline due to one spurious column at bin 28; 0 in S, 1 in A).
