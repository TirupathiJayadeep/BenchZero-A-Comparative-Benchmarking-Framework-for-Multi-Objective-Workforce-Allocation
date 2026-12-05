# BenchZero — Four-Objective Paper Alignment Implementation Plan (Pre-Code Approval Gate)

**Date:** 2026-12-05  
**Basis:** Phase 1 Audit (`reports/phase-1-paper-alignment-audit.md`) + Author Decisions (F1–F5 + Paper Defect Corrections 1–10)  
**Development Rule:** No source code modified until mathematically essential unresolved decisions (Section 6) are confirmed. Historical Git commits/tags and `results/official_run/` remain untouched; implementation will proceed on a dedicated development branch (e.g., `align-4d-paper`).

---

## 1. Detailed Implementation Plan (By Decision & Component)

### Stage 0: Branching & Immutability Setup
- Create dedicated branch `align-4d-paper` from current `master` (`f5c4ead`).
- Leave `results/official_run/` untouched on disk and create a separate output directory (e.g., `results/official_run_4d/`) for future Stage 8 execution.

### Stage 1: Mathematical Model & Feasibility Alignment (F2, F3, Defects 1–3)
1. **`benchzero/model/objectives.py` (`f3_skill_mismatch`, `evaluate`, `evaluate_batch`):**
   - Replace aggregate team skill capacity with literal **Equation (4)**:
     $$f_3(X) = \sum_{i \in W} \sum_{j \in T} x_{ij} \|\max(0, d_j - s_i)\|_1$$
   - Precompute task-worker shortfall cost matrix $M_{ij} = \sum_{k=1}^K \max(0, d_{jk} - s_{ik})$ (shape `(n, m)`), then $f_3(X) = \sum_{i,j} M_{ij} x_{ij}$. Note that $M_{ij}$ is independent of $X$, making $f_3$ **linear in $x_{ij}$** with zero cross-worker skill compensation.
   - Update `evaluate` and `evaluate_batch` to use Eq. (4) for $f_3$ and raw Eq. (5) for $f_4$.
2. **`benchzero/model/feasibility.py` (`f4_components`, `is_feasible`, `feasibility_report`):**
   - Replace D2 normalized components with literal **Equation (5)**:
     $$U_{\text{raw}}(X) = \sum_{j \in T} \max\left(0, r_j - \sum_{i \in W} x_{ij}\right), \qquad V_{\text{raw}}(X) = \sum_{i \in W} \max\left(0, L_i(X) - c_i\right)$$
     $$f_4(X) = U_{\text{raw}}(X) + \lambda \cdot V_{\text{raw}}(X)$$
   - Keep `U_raw` and `V_raw` separately observable in `feasibility_report()` and run diagnostics/metadata.
   - Enforce C1–C4 hard feasibility test $f_4(X) \le \text{feas\_tol}$ (`1e-9`) and structural checks (`A_ij`, `{0, 1}`).
3. **Config & Constants (`configs/experiment.json`, `benchzero/config.py`):**
   - Set approved $\lambda$ (`lambda_penalty`, pending confirmation **M1**).
   - Add `n_obj = 4`, `moead_population = 100` (or reuse `meta_population = 100` uniformly), and 4D reference direction config (`das_dennis` vs Riesz `energy`, pending **M5**).
   - Align `--smoke` CLI behavior (`benchzero/cli.py`) to read `cfg.profiles["smoke"]` cleanly rather than hardcoding mismatched constants.

### Stage 2: Four-Objective Pareto Operations & 4D Indicators (F1, Defect 8–9)
1. **`benchzero/pareto/dominance.py` & `benchzero/pareto/archive.py`:**
   - Remove 3D assumptions in docstrings and verify `Archive(dim=4)` stores 4D non-dominated sets `(f1, f2, f3, f4)`.
   - Archive behavior: For heuristic/metaheuristic solvers, store evaluated solutions (including $f_4 > 0$ solutions if unconstrained 4D / penalized front is selected, or feasible-first with penalized fallback — pending **M4**); for exact solvers, $f_4 = 0$ holds by hard constraints.
2. **`benchzero/solvers/base.py` (`SolverResult` & `RunSummary`):**
   - Replace `feasible_F3` / `front_F3` with 4D equivalents (`F4_all`, `front_F4`, plus backward-compatible feasible-only helper `feasible_F4` for diagnostics).
   - Separate **two distinct observables**: (a) optimization/Pareto front membership (4D `(f1, f2, f3, f4)` including penalized heuristic/metaheuristic solutions with $f_4 > 0$ per F1), and (b) strict feasibility rate (`mean(f4 <= feas_tol)`).
3. **`benchzero/metrics/` (4D Indicators):**
   - `reference_front.py`: Rename/update to `build_reference_front(list_of_F4, ...)` accepting shape `(N, 4)` arrays per instance. Handle exact-only degenerate coordinate 4 (`f4 = 0` when all reference points happen to be feasible → `range_4 = 1.0`, normalized `f̃_4 = 0.0 < 1.1`).
   - `normalization.py`: `Normalizer` supports shape `(N, 4)`; normalize by per-instance `R(I)` ideal/nadir (pending **M5** confirmation regarding Large instances lacking payoff tables).
   - `hypervolume.py`: Replace 3D-only slice implementation with **genuine 4D Hypervolume** `hv_4d(P, r)` (verified in installed `pymoo 0.6.2` `HV` / `moocore`, benchmarked at `0.0009 s` for 500×4 points, OR exact recursive 4D slice decomposition cross-checked against `pymoo.indicators.hv.HV` to `1e-12`). Reference point `ref = (1.1, 1.1, 1.1, 1.1)`.
   - `igd_plus.py`: Support shape `(N, 4)` (`d+(a, z) = ||max(a - z, 0)||_2` over all 4 coordinates).
   - `epsilon_indicator.py`: Implement Eq. (11) literally with `max_{k in {1,2,3,4}} (a_k - z_k)` over shape `(N, 4)`.
   - `spread.py`: Update `spread_4d` for 4D lexicographic sorting `(f1, f2, f3, f4)` (preserving descriptive-only status and edge-case conventions).
   - `compute.py`: Update `RunSummary` (`front_F4` / `evaluated_F4`) and `compute_metrics_table` to run in 4D `(f1, f2, f3, f4)`, updating column handling and ensuring `not_run` / `error` / empty-solution rules remain explicit.

### Stage 3: Solver Alignments Across All 8 Solvers (F1, F2, F4, F5)
How the 4-objective formulation affects each of the **8 solvers**:

1. **`milp_eps` (`benchzero/solvers/exact/milp_eps.py`):**
   - **Hard constraints:** Exact C1–C4 remain hard constraints, so $f_4(X) \equiv 0$ on every feasible MILP point ($s_4$ / $\varepsilon_4$ grid sweep is structurally degenerate at $\varepsilon_4 = 0$ since $f_4 = 0$ is mandatory; document explicitly why $\varepsilon_2$ sweep over $f_2$ and $\varepsilon_3$ over linear Eq. (4) $f_3$ characterizes the entire $f_4=0$ feasible Pareto surface, while returning full 4D vectors `(f1, f2, f3, 0)`).
   - **$f_3$ update (Eq. 4):** Simplify MILP model by removing all $m \cdot K$ auxiliary variables `z_jk` and constraints `(M4)`! Under Eq. (4), $f_3(X) = \sum_{i,j} M_{ij} x_{ij}$ is purely linear in $x_{ij}$, drastically reducing MILP size and memory!
   - **$f_2$ handling (Pending M2):** Either migrate to exact variance backend (`cp_model` / MIQCP if selected) OR switch HiGHS solver backend to OR-Tools `pywraplp` `HIGHS` (`SetNumThreads(1)`) for single-thread MAD proxy (`milp_mad_proxy`, with explicit non-global-optimality qualification).
   - **Single-threading (Pending M3):** Replace `scipy.optimize.milp` with `ortools.linear_solver.pywraplp.Solver.CreateSolver("HIGHS")` calling `SetNumThreads(1)` (already verified available in `ortools 9.15.6755`, zero new dependencies).
   - **Budget (F4):** Keep shared `3,600 s` roll-forward budget per instance, recording per-subproblem allocations, actual wall-clock durations, timeouts, and grid completion ratio (`completed_points / total_points`).

2. **`cp_lex` (`benchzero/solvers/exact/cp_lex.py` & `quantize.py`):**
   - **Hard constraints:** $f_4(X) \equiv 0$ identically; CP permutes `(F1', V', F3')` (`3! = 6` orderings; adding fixed $F_4 \equiv 0$ does not create new non-trivial orderings) and outputs 4D rescored vectors `(f1, f2, f3, 0.0)`.
   - **$f_3$ update (Eq. 4):** Replace quantized task-level shortfall variables `z_jk` with integer precomputed coefficients $M'_{ij} = \sum_{k=1}^K \max(0, d'_{jk} - s'_{ik})$, making `F3'` a direct linear sum $\sum_{i,j} M'_{ij} x_{ij}$ (faster CP-SAT propagation!).
   - **Single-threading & Budget (F4):** Already enforces `num_workers = 1` (`cp_workers = 1`) and shared `3,600 s` roll-forward budget; log per-stage budget allocations and timeouts.

3. **`greedy_cost` (`benchzero/solvers/heuristics/greedy_cost.py`):**
   - **No repair beyond greedy rule; penalized solution preserved:** Keeps cheapest-feasible-worker-first rule, returns single solution (whether feasible $f_4 = 0$ or understaffed $f_4 > 0$). Under F1, even an understaffed solution enters 4D indicator evaluation with its actual $(f_1, f_2, f_3, f_4)$ vector (while reporting feasibility rate = `0.0`!). Note: task sort key uses Eq. (4) or total task demand $\sum_k d_{jk}$ consistently.

4. **`list_balance` (`benchzero/solvers/heuristics/list_balance.py`):**
   - Returns single solution (feasible or understaffed with $f_4 > 0$) for 4D evaluation; updates rescored vector to Eq. (4) $f_3$ and Eq. (5) $f_4$.

5. **`nsga2` (`benchzero/solvers/meta/nsga2.py` & `common.py`):**
   - Change `WAPProblem` to **`n_obj = 4`** (`F = [f1, f2, f3, f4]`).
   - Constraint handling & capacity repair: Pending **M4** (remove hard capacity repair in `decode_single` so constraints C1 & C3 are genuinely penalized via $f_4$; choose whether selection uses feasibility-first `n_ieq_constr=1` + 4D archive of feasible/penalized points vs unconstrained 4D `n_ieq_constr=0`).
   - Archive stores 4D non-dominated solutions `(f1, f2, f3, f4)` for indicator evaluation.

6. **`nsga3` (`benchzero/solvers/meta/nsga3.py`):**
   - Change `WAPProblem` to **`n_obj = 4`** and update `get_reference_directions` to 4 objectives (matching MOEA/D reference directions choice, **M5**).
   - Keep `pop_size = 100`, `max_eval = 30,000` (300 gens) + `600 s` wall-clock cap (clarifying whether `600 s` cap applies to Small or Medium/Large only).

7. **`moead` (`benchzero/solvers/meta/moead.py`):**
   - **Decision F5.B:** Update population size from `N = 28` to **`N = 100`** with **4D** reference directions (pending **M5**: `energy` with `n_points=100` vs two-layer Das-Dennis), `RunningNormalizer(n_obj=4)`, and neighborhood matrix `B` over those 100 weight vectors.
   - Update child evaluation loop for 4D Tchebycheff scalarization and 4D archive updates.

8. **`saga` (`benchzero/solvers/meta/saga.py`):**
   - Update `RunningNormalizer(n_obj=4)`, 4D cyclical weight vectors (`N=100` or matching 4D direction count), 4D Tchebycheff delta for Metropolis acceptance, and 4D archive output.

### Stage 4: Statistical Analysis & Reporting Updates (Phases 6 & 9)
- Update `benchzero/reporting/tables.py`, `figures.py`, `report.py`, and `benchzero/stats/analysis.py` so:
  - Table 2 reflects exact backend & single-thread status + 4D formulation cleanly.
  - Table 3 & Table 4 derive strictly from the regenerated 4D official run (`results/official_run_4d/`).
  - Paper manuscript updates (Phase 9) correct Defects 1–10 (including rigorous PARTITION/3-PARTITION NP-hardness proof, corrected Friedman formula, updated `K=5`, `r_j`, shared budget clarification, and regenerated experimental tables/figures).

---

## 2. Complete Inventory of Affected Files

| Layer / Area | Files Affected | Reason |
|---|---|---|
| **Config & CLI** | `configs/experiment.json`, `benchzero/config.py`, `benchzero/cli.py` | 4D parameters, $\lambda$, `moead` pop=100, `--smoke` using `profiles.smoke` |
| **Model** | `benchzero/model/objectives.py`, `benchzero/model/feasibility.py` | Eq. (4) per-assignment `f3`, Eq. (5) unnormalized `f4`, `U_raw`/`V_raw` reporting |
| **Pareto & Metrics** | `benchzero/pareto/archive.py`, `benchzero/metrics/{reference_front,normalization,hypervolume,igd_plus,epsilon_indicator,spread,compute}.py` | Upgrade 3D `(N, 3)` pipeline to 4D `(N, 4)` + genuine 4D HV |
| **Solvers** | `benchzero/solvers/base.py`, `benchzero/solvers/exact/{milp_eps,cp_lex,quantize}.py`, `benchzero/solvers/meta/{common,nsga2,nsga3,moead,saga}.py`, `benchzero/solvers/heuristics/{greedy_cost,list_balance}.py` | 4D `WAPProblem`/`Archive`, Eq. (4) linear `f3` in MILP/CP, OR-Tools single-thread HiGHS (`SetNumThreads(1)`), MOEA/D `N=100`, capacity repair / `CV` alignment |
| **Stats & Reporting** | `benchzero/stats/analysis.py`, `benchzero/reporting/{tables,figures,report,verify}.py` | 4D column names (`front_F4`), updated Table 2 text, per-subproblem exact timing telemetry |
| **Tests** | `tests/conftest.py`, `tests/test_objectives.py`, `tests/test_feasibility.py`, `tests/test_metrics.py`, `tests/test_exact_milp.py`, `tests/test_exact_cp.py`, `tests/test_quantize.py`, `tests/test_meta_nsga2.py`, `tests/test_meta_all.py`, `tests/test_contract.py`, `tests/test_smoke_pipeline.py`, `tests/test_report.py`, `tests/test_architecture.py` | Update golden T0 oracle values for Eq. (4)/(5), 4D indicator tests, 1-thread HiGHS verification, MOEA/D `N=100` tests |
| **Docs & Reports** | `docs/{MATHEMATICAL_MODEL,ALGORITHM_DESIGN,PARETO_METRICS,BENCHMARK_DESIGN,RESEARCH_SPECIFICATION,DECISION_REGISTER}.md`, `reports/BenchZero_final.docx` / alignment report | Record revised decisions, NP-hardness reduction proof, Table 3/4/Fig 2–5 regeneration |
| **Legacy Cleanup** | `benchzero/instance/objectives.py`, `benchzero/instance/pareto.py` | Deprecate/remove unused duplicate helpers cleanly |

---

## 3. Dependency Analysis

| Option / Package | Status in `requirements.txt` & `AR-02` | Installed Version | Assessment |
|---|---|---|---|
| **`ortools.linear_solver` (`HIGHS`)** | Already allowed (`ortools>=9.8`) | `9.15.6755` (bundles **HiGHS 1.12.0**) | Verified `s.SetNumThreads(1) == True` and exposes `BestBound()`. Zero new dependencies needed to replace multi-threaded `scipy.optimize.milp`! |
| **`pymoo.indicators.hv.HV`** | Already allowed (`pymoo>=0.6.0`) | `0.6.2` (uses `moocore 0.3.2`) | Verified 4D HV (`500×4` in `0.0009 s`). Zero new dependencies needed for exact 4D Hypervolume! |
| **`highspy`** | Currently **forbidden** by `AR-02` (`test_ar02`) | `1.15.1` (installed in Python, not in `requirements.txt`) | Unnecessary if OR-Tools `HIGHS` (`SetNumThreads(1)`) is used. |
| **`pyscipopt` / `cvxpy` (MIQCP)** | **Not installed** and not in `requirements.txt` | None | Only needed if author mandates continuous MIQCP exact solving of $\sqrt{\frac{1}{n}\sum(L_i - \bar{L})^2}$ inside a quadratic MILP solver (not permitted under current dependencies). |

---

## 4. Impact of 4-Objective Formulation on Runtime and Feasibility

1. **Exact Solvers (`milp_eps` and `cp_lex`):**
   - **Huge speedup from Eq. (4) `f3`:** Removing all $m \cdot K$ continuous slack variables `z_jk` and $m \cdot K$ shortfall constraints `(M4)` shrinks the MILP by up to $40 \times 5 = 200$ variables & constraints and turns `f3` into a pure linear cost matrix $\sum M_{ij} x_{ij}$. Combined with CP-SAT's reduced integer constraint count, both `milp_eps` and `cp_lex` solve noticeably faster per subproblem!
   - **Single-thread constraint (`SetNumThreads(1)`):** Restricting HiGHS from ~12–16 threads to `1` thread guarantees paper single-thread compliance (`cpu_s <= wall_s`) at the cost of slower branch-and-bound per subproblem on Medium instances (`M1`–`M5`), likely producing more `TIME_LIMIT` partial grids on `M3`–`M5` under the shared `3,600 s` cap.
2. **Metaheuristics (`nsga2`, `nsga3`, `moead`, `saga`):**
   - **4D hypervolume / reference directions:** `NSGA-III` and `MOEA/D` scale from 28 reference directions to **100** directions (`MOEA/D` generations drop from ~1,071 sweeps of 28 to **300 generations of 100**, eliminating its current 38× generation asymmetry!).
   - **Non-dominated archive growth:** 4D fronts admit significantly more mutually non-dominated points than 3D fronts (especially if $f_4 > 0$ points are admitted), increasing Python archive maintenance overhead (`non_dominated_mask`) and pushing Medium/Large metaheuristics closer to the `600 s` wall-clock cap.
   - **Feasibility risk (CRITICAL — see Decision M4 below):** Removing `decode_single` capacity repair and/or removing feasibility-first `CV` selection drastically drops feasible rates on Medium/Large instances and creates degeneracy around $X = 0$!

---

## 5. Remaining Mathematically Essential Decisions Requiring Author Approval (M1–M5)

Before beginning Stage 1 code modifications, explicit resolution is required on five essential mathematical choices that `BenchZero.docx` leaves ambiguous or contradictory:

### M1. Value of $\lambda$ in Equation (5) ($f_4$)
`BenchZero.docx` Eq. (5) states $f_4(X) = \sum_j \max(0, r_j - \sum_i x_{ij}) + \lambda \sum_i \max(0, u_i(X) - c_i)$ with `"where λ > 0"`, without giving a numerical value.
- **Evidence found in repo:** Original pre-blueprint baseline (`1779307:configs/instances.json`) had `"lambda_penalty": 10` (applied to staffing in old code), while `DECISION_REGISTER.md` D2 set `1.0` for dimensionless `f4`. Because raw Eq. (5) compares unit headcounts ($1\dots n$) against overflow hours ($h_j \in [2, 10]$), $\lambda = 1.0$ treats 1 excess hour identically to 1 missing worker, whereas $\lambda = 10.0$ penalizes capacity overflow 10× more strongly.
- **Question:** Use **$\lambda = 1.0$** or **$\lambda = 10.0$**?

### M2. Exact $f_2$ Implementation in MILP Solver (F5.A)
True $f_2 = \sqrt{\frac{1}{n}\sum_i (L_i - \bar{L})^2}$ is nonlinear (non-linear SOCP / MIQCP). Neither `scipy.optimize.milp` nor OR-Tools `pywraplp` (`HIGHS`/`SCIP`) supports quadratic constraints in Python, and no external MIQCP solver (`pyscipopt`/`cvxpy`) is installed.
- **Options:**
  - **Option A (Recommended — Keep linear MAD surrogate + clarify guarantees, OR CP-SAT $\varepsilon$-constraint):** Retain `milp_mad_proxy` using single-threaded OR-Tools `HIGHS` explicitly labeled *"optimal for linear MAD-proxy model `milp_mad_proxy` only (surrogate for $f_2$)"* — preserves genuine HiGHS MILP + $\varepsilon$-constraint structure without external dependencies or false optimality claims; OR implement exact quantized variance $\varepsilon$-constraint using OR-Tools CP-SAT (`cp_model`, already permits $L_i^2$).
  - **Option B (Exact MILP Piecewise-Linear / Outer-Approximation of $\sum L_i^2$):** Linearize $L_i^2$ with piecewise linear tangent cuts inside single-threaded HiGHS MILP (solves within $\delta$-tolerance of true $f_2$ using permitted `ortools` only, at high binary-variable cost).
  - **Option C (Add external MIQCP dependency):** Install `pyscipopt` / `cvxpy` (violates zero-new-dependency preference / `AR-02`).

### M3. Single-Threaded MILP Backend (F5.C)
`scipy.optimize.milp` cannot restrict threads. We verified two working options installed in Python:
- **Option A (Recommended):** Use `ortools.linear_solver.pywraplp.Solver.CreateSolver("HIGHS")` with `SetNumThreads(1)`. Uses already-permitted `ortools` (`requirements.txt` untouched, `test_ar02` satisfied, verified `SetNumThreads(1) == True` and `BestBound()` supported).
- **Option B:** Use `highspy` directly (`h.setOptionValue("threads", 1)`), requiring removal of `highspy` from `AR-02` forbidden list and adding `highspy` to `requirements.txt`.

### M4. 4D Constraint Handling & Empty-Assignment Degeneracy (`X = 0`) under F1 + F2
We verified numerically on `S1` that under **Eq. (4) $f_3$** + **Eq. (5) $f_4$**, the empty zero assignment $X = 0$ evaluates to:
$$F(0) = (f_1 = 0.0,\; f_2 = 0.0,\; f_3 = 0.0,\; f_4 = \sum_j r_j > 0)$$
Because $X = 0$ strictly beats *every* feasible solution on $f_1$, $f_2$, and $f_3$:
1. Under unconstrained 4D dominance (`n_ieq_constr = 0`), $X = 0$ and all under-staffed empty/near-empty matrices are Pareto non-dominated against feasible fronts, pulling evolutionary search toward zero work (`0%` feasibility) and dominating 4D Hypervolume!
2. Meanwhile, `decode_single` currently applies a hard capacity repair (dropping tasks when $L_i > c_i$), which is not stated in `BenchZero.docx` §3 (`constraints penalized via f4`).
- **Options:**
  - **Option A (Recommended — Feasibility-first search, full 4D Pareto archive/evaluation):** Keep `out["G"] = f4` (feasibility-first constraint handling in NSGA-II/III, MOEA/D, SA-GA) so search actively converges to `f4 = 0` instead of $X=0$; remove/keep capacity repair as specified; retain non-dominated solutions from the final/archive population **with their actual $(f_1, f_2, f_3, f_4)$ vectors** (including $f_4 > 0$ solutions when solvers fail to reach feasibility, or alongside feasible points filtered against unconstrained dominance? Note: if $f_4 > 0$ points enter unconstrained 4D `non_dominated_set`, $X=0$ or minimally staffed points will still out-volume exact $f_4=0$ solvers unless a feasible-dominates-infeasible rule or restricted nadir bound is used!).
  - **Option B (Literal unconstrained 4D everywhere):** Remove `out["G"]` and capacity repair completely; treat $f_4$ purely as an unconstrained 4th objective (pure mathematical adherence to Eq. (7), despite $X=0$ degeneracy).

### M5. Normalization on Large Instances & 4D MOEA/D Reference Directions (`N = 100`)
1. **Normalization (#9):** `BenchZero.docx` §5 says normalize by payoff-table bounds, which **do not exist** on Large instances (`L1`–`L5`) because exact solvers are not executed (`exact_on_large=false`). Confirm keeping per-instance empirical reference-front `[ideal, nadir]` normalization across all 4 coordinates `(f1, f2, f3, f4)` (with `range_4 = 1.0` fallback when all points have identical $f_4 = 0$).
2. **4D MOEA/D `N = 100` Directions (F5.B):** In 4D, Das-Dennis simplex lattice sizes are $\binom{p+3}{3} \in \{56, 84, 120\}$, never `100`. Confirm using `pymoo.util.ref_dirs.get_reference_directions("energy", 4, 100, seed=1)` (already verified returning exact `100` uniformly distributed 4D directions) for both MOEA/D (`N=100`) and NSGA-III/SA-GA (or `energy(4, 100)` vs Das-Dennis `p=6` = 84 for NSGA-III).
