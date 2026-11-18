# STATISTICAL_ANALYSIS.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Exact calculations, assumptions, sensitivity analyses, output formats and validation tests for `benchzero/stats/`. Metric definitions: `PARETO_METRICS.md`. Table schemas: `BENCHMARK_DESIGN.md` §9. Decision D12 applies. Everything here is computed **from stored runs only**; no number is typed by hand.

---

## 1. Design and assumptions

- **Blocks** = the 15 benchmark instances (N = 15). **Treatments** = the 8 solvers (k = 8). The response is the **seed-mean relative hypervolume** `hv_rel` (higher = better). The paper ranks by HV; IGD⁺ and ε⁺ are supplementary (§7).
- Friedman + Nemenyi are the paper's tests. No Wilcoxon, no parametric tests, no additional corrections (Nemenyi already controls the family-wise error rate for all pairwise comparisons).
- Assumptions to be stated in the report: (a) instances are independent blocks; (b) the 15 instances are a **designed suite**, not a random sample — inference concerns this suite; (c) the Nemenyi/χ² approximations are recommended for N > 10 and k > 5 (Demšar 2006); N = 15, k = 8 satisfies this, the complete-case sensitivity analysis (N = 10) does not and is labelled approximate; (d) solvers that were not run (exact on L1–L5) receive the worst rank by convention (D12) — this is a convention, not a measurement, and §6 quantifies its effect.

## 2. Input

`metrics_by_instance_solver.csv` pivoted to a matrix `H` of shape (N, k): rows = instances in the order of `configs/instances.json`, columns = solvers in `SOLVER_KEYS` order, entries `hv_rel` (seed mean). Validation (`StatsError` otherwise): no NaN, 0 ≤ entry ≤ 1 + 1e-9, exactly N·k cells, N ≥ 2, k ≥ 2.

## 3. Ranking (`stats/ranking.py`) **[paper: ranks by HV, worst rank for unfinished exact runs; N = 15 and the not-run/time-limited handling are APPROVED D12]**

For each row i: `vals = np.round(H[i], 12)`; `rank_i = scipy.stats.rankdata(-vals, method="average")` (rank 1 = largest HV; ties share the average rank).
Mean rank R_j = (1/N) Σ_i rank_ij.
**Mandatory invariants (raise `StatsError` on violation):**
1. Σ_j R_j = k(k+1)/2 (|error| ≤ 1e-9).
2. For every solver, Σ_i rank_ij is an integer multiple of 0.5 (|error| ≤ 1e-9).
3. Every row of ranks sums to k(k+1)/2.
(These three checks would have rejected the mean-rank table printed in the draft paper: its eight values sum to 34.4 instead of 36.)

## 4. Friedman test (`stats/friedman.py`) **[test is PAPER-DERIVED (Eq. 13); tie correction and Iman–Davenport are APPROVED D19]**

H0: all k solvers have the same distribution of `hv_rel` across instances (equal expected rank). H1: at least one differs.
Statistic with tie correction:
- χ²_raw = [12N / (k(k+1))] · [ Σ_j R_j² − k(k+1)²/4 ]
- tie sum T = Σ_i Σ_g (t_g³ − t_g), g over groups of tied values within row i (t_g = group size)
- C = 1 − T / (N·k·(k² − 1))
- **χ²_F = χ²_raw / C**, df = k − 1, p = `scipy.stats.chi2.sf(χ²_F, k−1)`.
If C = 0 (all values tied in every row) → report `statistic = NaN`, `p = NaN`, `note = "all solvers tied"`.
Cross-check (test and runtime assertion): `scipy.stats.friedmanchisquare(*columns)` must agree to 1e-9 for χ² and p.
Supplementary Iman–Davenport: F_F = (N−1)·χ²_F / (N(k−1) − χ²_F), df₁ = k−1, df₂ = (k−1)(N−1), p = `scipy.stats.f.sf`. If the denominator ≤ 0 → NaN.
Report p exactly in scientific notation (`{:.3e}`); if p < 1e-16 print `< 1e-16`. Never write "p = 0" or "p ≈ 0".

## 5. Nemenyi post-hoc (`stats/nemenyi.py`) **[CD is PAPER-DERIVED (Eq. 14); pairwise p-values are APPROVED D19]**

SE = sqrt( k(k+1) / (6N) ).
q_range = `scipy.stats.studentized_range.ppf(1 − α, k, np.inf)`; Demšar's critical value q_α = q_range / √2.
**Critical difference CD = q_α · SE.** Two solvers differ significantly (family-wise level α = `friedman_alpha`) iff |R_a − R_b| > CD.
Pairwise p-value: p_ab = `studentized_range.sf( √2 · |R_a − R_b| / SE, k, np.inf )` (equals α exactly when |ΔR| = CD). Output the full k×k matrix of |ΔR| and p.
Interpretation rule: pairwise statements are made **only if** the Friedman test rejects at α; otherwise the report prints "Friedman test not significant; no post-hoc conclusions". Groups for the CD diagram: maximal sets of solvers (sorted by rank) whose rank span ≤ CD.

## 6. Sensitivity analyses (proposed; reported next to the main result once approved) **[APPROVED D12, D19]**

| ID | Description | Data |
|---|---|---|
| S1 complete-case | Only the 10 instances (S1–S5, M1–M5) on which all 8 solvers were executed; N = 10, k = 8. Reference fronts unchanged. Labelled "approximate (N ≤ 10)". | no imputation |
| S2 without exact solvers | 6 solvers (heuristics + metaheuristics) on all 15 instances; N = 15, k = 6. **Reference front and normalization are recomputed from the 6 retained solvers** (`compute_metrics_table(summaries, cfg, solver_subset=…)`; the stats stage writes `metrics_subset_no_exact.csv`). | no imputation |
| S3 descriptive by regime | per regime × solver: mean, median, std, min, max of `hv_rel` (seed means) and of `runtime_wall_s`; feasibility rate; for exact solvers the count of points per `PointStatus` | descriptive only |
The report must state whether S1/S2 agree with the main ranking (same ordering of the top group) — as a factual comparison of numbers, without adding claims.

## 7. Supplementary indicator tests **[APPROVED D19]**
Repeat §3–§5 for `igd_plus` and `eps_plus` (lower = better ⇒ rank by `+vals`; NaN placed last, ties averaged), labelled **supplementary**. They are not used for headline claims. The NaN cells come from empty fronts (PARETO_METRICS §8).

## 8. Output files (`results/<run>/stats/`) **[APPROVED D19 for every file beyond rank matrix, mean ranks, Friedman and Nemenyi CD]**

| File | Content |
|---|---|
| `rank_matrix.csv` | N×k per-instance ranks (index = instance id) |
| `mean_ranks.csv` | solver, mean rank, order |
| `friedman.json` | `metric, N, k, chi2_raw, tie_correction, chi2, df, p, iman_davenport_F, iman_davenport_p, alpha, scipy_agreement` |
| `nemenyi.json` | `alpha, q_range, q_alpha, SE, CD, groups (list of lists), post_hoc_interpretable (bool)` |
| `nemenyi_pairwise.csv` | long format: solver_a, solver_b, abs_rank_diff, p, significant |
| `sensitivity_S1.json`, `sensitivity_S2.json` | same fields as friedman+nemenyi for the subset, plus `N`, `k`, `label` |
| `descriptive_by_regime.csv` | S3 table |
| `improvement_nsga3_vs_nsga2.json` | `per_instance_percent` (15 values), `mean_percent`, `median_percent`, `per_regime_mean_percent`, `n_instances_nsga3_better` |
| `runtime_variability.csv` | per regime × solver: mean over instances of the across-seed std of `runtime_wall_s` (stochastic solvers) |
| `supplementary_igd_plus.json`, `supplementary_eps_plus.json` | as friedman/nemenyi |
| `stats_summary.json` | **every number cited in the paper** (single source), with keys documented in `report/README_numbers.md` |
Improvement formula: for instance i with seed-mean HV values h₃ (NSGA-III) and h₂ (NSGA-II): improvement_i = 100·(h₃ − h₂)/h₂ (undefined if h₂ = 0: stored as null and excluded, count reported). The paper's "average improvement" must use `mean_percent` as defined here.
The abstract's runtime-variance statement may be kept **only if** `runtime_variability.csv` supports it; otherwise it must be removed.

## 9. Reporting rules
- Table numbers: HV/IGD⁺/ε⁺/spread 3 decimals; runtimes 2 decimals (seconds); ranks 2 decimals; χ² 2 decimals; CD 3 decimals; p scientific 3 significant digits.
- Always print N, k, α and the number of imputed (not-run) cells.
- Wording follows RESEARCH_SPECIFICATION §5. "Practically meaningful" is judged by reporting the HV difference and rank difference together; no threshold is invented.
- Smoke runs: tests execute, but the report stamps "SMOKE RUN" and writes no `paper_tables/`.

## 10. Validation tests (expected values verified by an independent script)

| ID | Test | Expected |
|---|---|---|
| ST-1 | Worked example H = [[.9,.8,.7,.7],[.95,.85,.7,.6],[.9,.9,.5,.4]] (N=3, k=4): per-row ranks | [1,2,3.5,3.5], [1,2,3,4], [1.5,1.5,3,4] |
| ST-2 | Same example: mean ranks | (1.166667, 1.833333, 3.166667, 3.833333) |
| ST-3 | Same example: χ²_raw, tie sum T, C, χ²_F, p | 8.000000, 12, 0.933333, 8.571429, 0.0355665 (±1e-6) |
| ST-4 | Same example: agreement with `friedmanchisquare` | ≤ 1e-9 |
| ST-5 | Same example: Iman–Davenport F | 40.0 (±1e-9) |
| ST-6 | Critical values q_α for k = 2..10 | 1.960, 2.343, 2.569, 2.728, 2.850, 2.949, 3.031, 3.102, 3.164 (±2e-3) |
| ST-7 | CD(k=8, N=15); CD(k=8, N=10); CD(k=6, N=15) | 2.711, 3.320, 1.947 (±1e-3) |
| ST-8 | Pairwise p for k=8, N=15, |ΔR| = 2.85; and p at |ΔR| = CD | 0.031201 (±1e-6); 0.05 (±1e-9) |
| ST-9 | Invariant violation (hand-made rank matrix whose means sum to 34.4) | raises `StatsError` |
| ST-10 | A row of identical values | all ranks = (k+1)/2 |
| ST-11 | NaN handling for lower-is-better metrics | NaN ranked last, ties averaged |
| ST-12 | Subset analysis S2 recomputes R | reference-front size differs from the full run in a synthetic case where exact solvers contribute unique points |
| ST-13 | `stats_summary.json` contains every key named in §8 and is deterministic across two executions | exact equality |
