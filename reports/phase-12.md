# Phase 12 — Statistical Analysis

**Status:** COMPLETE
**Commit:** (see git log)
**Tag:** `phase-12-done`

## Summary

Implements the full non-parametric statistical analysis pipeline per
STATISTICAL_ANALYSIS.md §§1–10. All computations are from stored runs only;
no number is typed by hand.

## Files Created / Modified

### New files

| File | Description |
|------|-------------|
| `benchzero/stats/__init__.py` | Package exports |
| `benchzero/stats/ranking.py` | Fractional ranking with tie-breaking and 3 mandatory invariants |
| `benchzero/stats/friedman.py` | Friedman test with tie correction, Iman–Davenport F, scipy cross-check |
| `benchzero/stats/nemenyi.py` | Nemenyi post-hoc: SE, q_alpha, CD, pairwise p-values, CD groups |
| `benchzero/stats/analysis.py` | Full analysis pipeline: main HV analysis, S1/S2/S3 sensitivity, supplementary IGD+/eps+ tests, improvement NSGA-III vs NSGA-II, runtime variability, stats_summary.json |
| `tests/test_stats.py` | 26 tests covering ST-1 through ST-13 |

### Modified files

| File | Change |
|------|--------|
| `benchzero/cli.py` | Added `stats` subcommand; `all` now chains run → metrics → stats |

## Test Coverage (ST-1 through ST-13)

| Test ID | Description | Status |
|---------|-------------|--------|
| ST-1 | Per-row ranks of worked example | PASS |
| ST-2 | Mean ranks of worked example | PASS |
| ST-3 | χ²_raw=8.0, T=12, C=0.9333, χ²_F=8.5714, p≈0.0356 | PASS |
| ST-4 | Agreement with `scipy.stats.friedmanchisquare` (≤1e-9) | PASS |
| ST-5 | Iman–Davenport F = 40.0 | PASS |
| ST-6 | Critical values q_α for k=2..10 (±2e-3) | PASS |
| ST-7 | CD(8,15)≈2.711, CD(8,10)≈3.320, CD(6,15)≈1.947 | PASS |
| ST-8 | Pairwise p(ΔR=2.85)≈0.031, p(ΔR=CD)=0.05 | PASS |
| ST-9 | Invariant violation (mean ranks sum ≠ k(k+1)/2) raises StatsError | PASS |
| ST-10 | Identical values → all ranks = (k+1)/2 | PASS |
| ST-11 | NaN ranked last (both directions), ties averaged | PASS |
| ST-12 | Subset S2 recomputes reference front | PASS |
| ST-13 | stats_summary.json deterministic + all required keys present | PASS |

## Output Files Produced (§8)

- `stats/rank_matrix.csv` — N×k per-instance ranks
- `stats/mean_ranks.csv` — solver, mean rank, order
- `stats/friedman.json` — full Friedman test results
- `stats/nemenyi.json` — CD, groups, interpretability flag
- `stats/nemenyi_pairwise.csv` — pairwise |ΔR|, p, significant
- `stats/sensitivity_S1.json` — complete-case (N=10, k=8)
- `stats/sensitivity_S2.json` — without exact solvers (N=15, k=6)
- `stats/descriptive_by_regime.csv` — S3 descriptive statistics
- `stats/improvement_nsga3_vs_nsga2.json` — per-instance and aggregate improvement
- `stats/runtime_variability.csv` — per regime × solver runtime std
- `stats/supplementary_igd_plus.json` — supplementary IGD+ test
- `stats/supplementary_eps_plus.json` — supplementary ε+ test
- `stats/stats_summary.json` — single source of truth for paper numbers

## Key Technical Notes

1. **scipy cross-check**: `scipy.stats.friedmanchisquare` applies tie correction
   internally and returns the corrected χ² (not the raw). Our cross-check
   compares the corrected chi2_F against scipy's statistic (agreement ≤1e-9).

2. **Sensitivity S2**: Recomputes reference fronts from the 6 non-exact solvers
   via `compute_metrics_table(summaries, cfg, solver_subset=...)`, producing
   a separate `metrics_subset_no_exact.csv`.

3. **CD groups**: Maximal sets of rank-sorted solvers whose rank span ≤ CD,
   computed only when the Friedman test is significant.

## Full Test Suite

- **217 tests**, all PASS in ~11s.
- `python docs/audit/consistency_audit.py` → TOTAL PROBLEMS: 0.
