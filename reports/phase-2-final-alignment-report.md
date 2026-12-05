# BenchZero — Phase 2 Paper Alignment Final Report

**Branch:** `align-4d-paper` (branched from untouched `master` at `f5c4ead`)  
**Legacy Artifacts Preserved:** `results/official_run/` and canonical `BenchZero.docx` remain completely untouched.  
**Author Decisions Enforced:** F1, F2, F3 / A1 ($\lambda = 1.0$), F4, F5.A / A2 (`pyscipopt` single-threaded MIQCP/SOCP), F5.B / A5 ($N=100$ Riesz $s$-energy 4D directions), A4 (no capacity repair + penalized $f_4 > 0$ fallback archive).

---

## 1. Summary of Completed Alignment Changes

1. **Mathematical Formulation (`benchzero/model/objectives.py`, `feasibility.py`, `configs/experiment.json`, `benchzero/config.py`)**:
   - **F1 (4D Objective Space):** `n_obj = 4` (`schema_version = 2`), native 4D Pareto optimization over $(f_1, f_2, f_3, f_4)$ across all solvers, storage, metrics, and statistical ranking.
   - **F2 (Eq. 4 Per-Assignment Skill Mismatch):** Implemented exact per-assignment formula $f_3(X) = \sum_{i \in W} \sum_{j \in T} x_{ij} \|\max(0, d_j - s_i)\|_1$ via `pair_skill_shortfall_matrix()` consistently across `objectives.py`, `milp_eps.py`, and `cp_lex.py`/`quantize.py`.
   - **F3 / A1 (Eq. 5 Raw Penalty, $\lambda = 1.0$):** Implemented $f_4(X) = U(X) + \lambda V(X)$ using raw worker shortfall $U = \sum_j \max(0, r_j - \sum_i x_{ij})$ and raw overtime hours $V = \sum_i \max(0, L_i(X) - c_i)$.

2. **Pareto Dominance & 4D Metrics (`benchzero/metrics/`, `benchzero/benchmark/storage.py`, `benchzero/solvers/base.py`)**:
   - Implemented `build_reference_front` in 4D, `Normalizer` in $[0, 1]^4$, exact 4D `hv_4d` (via `moocore`/`pymoo` exact HV engine, cross-checked against 4D Monte Carlo & unit hypercubes), 4D `igd_plus`, 4D `eps_plus`, 4D `spread_4d`, and `relative_hv`.
   - `storage.load_summaries()` and `metrics.compute.compute_metrics_table()` evaluate full 4D fronts (`RunSummary.F4`), keeping penalized $f_4 > 0$ fallback fronts in 4D evaluation when no feasible solution was found (`n_feasible == 0` with `len(F4) > 0`), while preserving `feasibility_rate = n_feasible / n_solutions`.

3. **Metaheuristics & Constructive Heuristics (`benchzero/solvers/meta/*`, `benchzero/instance/generator.py`)**:
   - **A4:** Removed implicit capacity-stripping repair from `decode_single()`. `WAPProblem` passes all 4 objectives $(f_1, f_2, f_3, f_4)$ (`n_obj = 4`) with `G = f4 - feas_tol` for feasibility-first search.
   - Added `FeasibleFallbackArchive` (shared by `ArchiveCallback`, `MOEADSolver`, and `SAGASolver`) which retains feasible non-dominated 4D points whenever found, or falls back to non-dominated penalized $f_4 > 0$ points when zero feasible solutions were discovered.
   - **F5.B / A5:** Added `make_ref_dirs()` using `pymoo` `"energy"` (Riesz $s$-energy, `n_dim=4, n_points=100, seed=1`) shared across `NSGA3Solver`, `MOEADSolver` ($N = 100$), and `SAGASolver` ($P = 100$).

4. **Exact Solvers (`benchzero/solvers/exact/milp_eps.py`, `cp_lex.py`, `quantize.py`)**:
   - **F5.A / A2:** Rewrote `MilpEpsSolver` on **PySCIPOpt (`pyscipopt==6.3.0`)** with model `"exact_miqcp_eps"`, optimizing exact continuous $f_1$, exact quadratic standard deviation $f_2$ via the rotated SOC constraint $\sum_i (L_i - \bar{L})^2 \le n f_2^2$, linear Eq. (4) $f_3$, hard constraints $C_1$–$C_4$ ($f_4 = 0$), and single-threaded enforcement (`parallel/maxnthreads=1`, `lp/threads=1`, `timing/clocktype=2`).
   - Updated `quantize.py` (`m_prime`) and `cp_lex.py` (`cp_true_std_quantized`, `cp_workers=1`) to use Eq. (4) per-assignment $f_3'$.

5. **Reporting & Documentation (`benchzero/reporting/tables.py`, `figures.py`, `docs/`)**:
   - Updated `TABLE2_DATA` to document `"exact_miqcp_eps"` (single-threaded SCIP MIQCP/SOCP) and 4D Riesz $s$-energy $N = 100$ metaheuristics.
   - Updated `plot_figure4_front_projections()` to plot penalized fallback points (`f4 > 0`) when no feasible points exist on M1.
   - Added Phase 2 Alignment Addenda in `docs/DECISION_REGISTER.md` and `docs/MATHEMATICAL_MODEL.md` (preserving the corrected `PARTITION` / `3-PARTITION` NP-hardness reduction).

---

## 2. Verification & Test Results

- **Full Test Suite (`python -m pytest -q` after final code commit `f2c3b7c`):**
  - **232 passed, 0 failed, 0 skipped** in `242.49 s` (covers config, objectives, feasibility, 4D normalization/HV/IGD+/eps+/spread + 5,000-point 4D HV benchmark, heuristics, all 4 metaheuristics including A4 fallback, single-threaded SCIP MIQCP against `T0` brute force, quantized CP-SAT against `T0` brute force, contracts `SV-01..SV-07`, architecture rules `AR-01..AR-06`, stats, reporting, and the full `--smoke` CLI integration test).
- **Standalone Clean Smoke Benchmark (`python -m benchzero all --smoke --out results/test_smoke_run_4d`):**
  - Executed `24/24` jobs cleanly across `S1`, `S2`, and `M1` (`not_run=0`, `errors=0`, `exit_code=0`, total wall-clock `213.17 s`).
  - `S1__milp_eps`: `completed` in `9.92 s` (`4` Pareto points); `S2__milp_eps`: `completed` in `6.82 s` (`5` Pareto points).
  - `M1__milp_eps`: `time_limit` at `60.55 s` (`3` feasible Pareto points).
  - `M1` metaheuristics (`E = 2,000` without repair): returned `8–18` non-dominated penalized $f_4 > 0$ fallback points (`status=no_feasible_found`, `0.94–2.43 s`).
  - `verify`: `VERIFICATION SUCCESS: Verification successful: all file hashes match and recomputations verified`.

---

## 3. Observed Runtime Characteristics & Remaining Differences vs. Manuscript

1. **Metaheuristic Feasibility on `M1`/`L1` Without Capacity Repair (A4):**
   - Standalone `E = 30,000` checks on `M1` ($100 \times 20$) and `L1` ($500 \times 100$) showed `nsga2` (`16.07 s` / `74.49 s`) and `moead` (`29.62 s` / `61.95 s`) returned penalized $f_4 > 0$ fallback fronts (`n_sol = 3..26`, `n_feasible = 0`) because uniform random `[0, 1]^nm` initialization at threshold `0.5` assigns ~50% of pairs and exceeds capacity before 300 generations can drop density to $O(r_j / n)$ without repair. Constructive heuristics (`list_balance`, `greedy_cost`) and exact MIQCP (on M1) find $f_4 = 0$ feasible solutions, producing genuine empirical trade-offs under the canonical A4 rules.
2. **Canonical Paper (`BenchZero.docx`) Corrections Needed Once Official 4D Run Completes:**
   - Update `BenchZero.docx` after executing the overnight 15-instance official 4D benchmark: specify exact MILP/MIQCP formulation for $f_2$ (continuous SOCP via SCIP), $\lambda = 1.0$ in Eq. (5), 4D Riesz $s$-energy reference directions ($N = 100$) for NSGA-III / MOEA/D / SA-GA, exact per-instance empirical normalization $R(I)$, the corrected general-duration `PARTITION` NP-hardness reduction, tie-corrected Friedman statistics, and regenerated 4D Tables 2–4 & Figures 2–5.

---

## 4. Overnight Official 4D Benchmark Execution Command

Use a **clean (non-existent) output directory** so `runs_index.csv` is created cleanly from 0 rows:

```powershell
# Recommended multi-core process-parallel launch (~2.5-4 hours on 6+ cores; solvers remain 1-thread each):
python -m benchzero all --config configs/experiment.json --out results/official_run_4d --workers 6

# Strictly sequential single-worker launch (~12-21 hours worst case; ideal with /goal overnight):
python -m benchzero all --config configs/experiment.json --out results/official_run_4d --workers 1
```

After completion, verify hashes and full recomputation integrity via:

```powershell
python -m benchzero verify --run-dir results/official_run_4d
```
