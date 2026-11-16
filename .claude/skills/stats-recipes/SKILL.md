---
name: stats-recipes
description: Statistical recipes for the agentvar study - disagreement probability V, the S×E interaction theta, action distance, interval methods A/B/C, known-p calibration simulation, Holm, zero-event upper bounds and the PROTOCOL §8 result classification. Use when writing or running analysis code or simulations.
---
# Statistical recipes

## Core estimators
- Per task i, cell c, with r runs and k successes: `v_ic = 2k(r−k) / (r(r−1))` (unbiased for `2p(1−p)` under i.i.d. runs).
- `V_c = mean_i v_ic` over the fixed 24-task panel.
- `theta = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]` (CRN-paired by task and rep).
- Action distance: canonical sequence = list of `name|args_canonical`; pairwise Levenshtein / max(len); average over the r(r−1)/2 pairs; then mean over tasks. Same theta form for distance.
- Single-factor contrasts at the reference levels (e.g. `S|D0,E0 = V(D0,S1,E0) − V(D0,S0,E0)`). Family ≤6, Holm on the secondary ones.

## Interval methods (choose primary in Phase 4 via simulation; freeze in Phase 5)
- **A. Split-pair blocks:** reps → disjoint pairs (r=4 → {1,2},{3,4}). Per pair, `v_ic = 1[outcomes differ]`; compute theta per pair; combine (mean, SE across pairs / within-task resampling). Fragile with 2 pairs and rare events — say so.
- **B. Simultaneous binomial bounds:** Clopper–Pearson for each p_ic at level 1−α/(#task×cell used); propagate to bounds on 2p(1−p) (non-monotone: max at p=0.5 if the interval contains 0.5) and then to theta by interval arithmetic. Conservative, possibly very wide.
- **C. Within-cell rep bootstrap:** tasks fixed; resample runs within each task×cell (paired across cells by rep index to preserve CRN); percentile/BCa interval for theta. Check small-r behaviour.
- **Task bootstrap (sensitivity only):** resample tasks paired across cells; label "approximate sensitivity analysis; does not guarantee coverage for future tasks".

## Known-p calibration simulation
1. Build scenarios: task p's drawn from pilot-informed distribution (e.g. Beta fit to pilot success rates), cell shifts that produce theta ∈ {0, ±0.05, ±0.10, ±0.20}, plus rare-event scenarios (most p near 0/1).
2. Simulate r ∈ {4,6} Bernoulli runs per task×cell, ≥1000 replicates, seed from `H("calib","sim",scenario,rep,0)`.
3. Report per method: coverage of true theta, median width, P(classified "informative"), P("precise bound" with delta), P("inconclusive").
4. Pick the primary method with coverage ≥ nominal−2pp and the best informativeness; record in PILOT.md.

## Zero events
If no disagreement is observed in n independent task-runs, report the one-sided 95% upper bound (exact: `1 − 0.05**(1/n)`, ≈3/n). Never collapse a zero-width bootstrap interval into "no effect".

## Classification (PROTOCOL §8)
```
if CI excludes 0: "informative effect" (still report magnitude vs delta)
elif CI ⊂ [−delta, +delta]: "precise bound"
else: "inconclusive"
```
`delta` is frozen before main data. Classification is written to `results/numbers.json["classification"]`.

## Output conventions
All numbers → `results/numbers.json` (flat keys, e.g. `theta.point`, `theta.ci_low`) and `results/macros.tex`
(`\newcommand{\thetaPoint}{0.042}`; macro names letters only). Tables → `results/tables/*.tex`. Figures → `results/figs/*.pdf` with the script name in a comment.
