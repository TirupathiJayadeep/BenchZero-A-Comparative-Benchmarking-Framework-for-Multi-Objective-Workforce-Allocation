# BenchZero — Publication Readiness Diagnosis and Claim Audit

- **Git Branch / HEAD:** `align-4d-paper` (`e57b6fe12962c5b0063453bdb98b646b17f555d3`)
- **Official 4D Benchmark Directory (immutable):** `results/official_run_4d/` (240 planned records: 230 executed, 10 approved `NOT_RUN` on `L1–L5`, 0 errors; `verify` passed)
- **Manuscript Audited:** `BenchZero.docx` (211 paragraphs, 5 tables, 13 OMML equations, 1 inline shape)
- **Status:** Read-only diagnosis and claim audit complete. **No source files, configurations, official benchmark outputs, or `BenchZero.docx` have been modified.**

---

## Executive Summary

1. **Priority 1 (Metaheuristic Feasibility):** The `0%` feasibility of NSGA-II, NSGA-III, MOEA/D, and SA-GA on all 5 Medium (`M1–M5`) and 5 Large (`L1–L5`) instances is **not a coding bug in objective evaluation or fallback handling** — `f4`, `FeasibleFallbackArchive`, and the feasibility-first checks work as designed under Author Decisions F1 and A4. Instead, it is a structural scaling mismatch caused by **unrepaired dense `U(0, 1)` random initialization (`≥ 0.5` threshold)** combined with **single-coordinate polynomial mutation (`prob_var = 1/(n·m)`)** and a **fixed `E = 30,000` evaluation budget**, which forces every initial candidate to assign **12× to 32× too many worker-task pairs**, yielding `U = 0` but massive capacity overload `V ∈ [0.37, 16,031.73]`. Constructive `list_balance` and `greedy_cost` avoid this trap completely (`100%` feasibility) because they respect worker capacity sequentially during construction.
2. **Priority 2 (Runtime Reliability):** Of the 230 executed runs in `results/official_run_4d/`, **81 runs have `wall_s - cpu_s > 5 s`**, **52 exceed `15 s`**, **28 exceed `60 s`**, and **13 exceed `300 s`** (peaking at `39,633.4 s` wall vs `7.47 s` CPU on `S4__moead__s1`). Because `SolverAdapter.run()` and all wall-clock stopping checks (`budget_s`) use `time.perf_counter()`, Windows standby periods **both inflated reported wall-clock runtimes (corrupting Figure 2, Figure 3, Table 3 `Runtime (s)`, and `stats/runtime_variability.csv`) AND prematurely terminated 7 individual runs before reaching their CPU/evaluation budgets** (`S4__moead__s1`, `M5__moead__s2`, `S4__cp_lex__sNA`, `S5__cp_lex__sNA`, `M3__milp_eps__sNA`, `M5__milp_eps__sNA`, `L4__saga__s1`). Raw wall-clock runtime comparisons from `official_run_4d` are therefore **not scientifically valid** without either using `runtime_cpu_s` (and noting the 7 standby-truncated runs) or executing a controlled non-sleep timing rerun into a separate directory.
3. **Priority 3 (Manuscript Audit):** Virtually every empirical claim in `BenchZero.docx` (Abstract, Table 1, Table 3, Table 4, Figures 2–5 references, Results, Discussion, Conclusion) is **stale, fabricated/pre-revision, or directly contradicted** by both the 4D formulation and the verified `official_run_4d/` measurements (for example, `BenchZero.docx` claims NSGA-III beats NSGA-II by `6.1%` and reaches Medium `HV = 0.84` / Large `HV = 0.79`, whereas measured 4D `official_run_4d` gives Medium `HV = 0.000`, Large `HV = 0.000`, NSGA-III vs NSGA-II `-3.22%` on Small, and `List-Balance` ranked #1 at `2.33`). Furthermore, `BenchZero.docx` still contains corrupted PDF-to-DOCX text (`machine`, `2, if worker i is NOT assigned`, `rmin`, invalid GAP unit-duration NP-hardness sketch, unfixed Friedman equation denominator `12N/(k+1)`, wrong `N=16-core/64GB` hardware, `3,600 s per ε-grid point`, placeholder bibliography entries, and 4 missing result figures).
4. **Priority 4 (Figures & Tables Code):** Six concrete reporting/figure defects exist in code (`figures.py`, `registry.py`, `tables.py`, `stats/friedman.py`, `stats/analysis.py`, `metrics/compute.py`), including `"MILP + ε-constraint"` still printed in Figures 2–5, overlapping `NSGA-II (4.77)`, `NSGA-III (5.03)`, and `SA-GA (5.03)` labels in Figure 5, an inaccurate description of Greedy-Cost in Table 2, `0.0` vs `NaN` confusion for `NOT_RUN` `hv_rel` cells in `report.md` / `rank_matrix.csv`, and `scipy_agreement: false` / hardcoded `"metric": "hv_rel"` in supplementary Friedman JSONs.

---

## 1. Priority 1 — Metaheuristic Feasibility Diagnosis

### 1.1 Empirical Failure Profile (`results/official_run_4d/`)

- **Small (`S1–S5`, `n ∈ {10, 25, 50}`, `n_var ∈ [30, 750]`):**
  - `saga`: `15/15` (`100.0%`) feasible, mean `hv_rel = 0.643`.
  - `nsga2`: `14/15` (`93.3%`) feasible, mean `hv_rel = 0.684` (only `S5` seed `2` failed: `f4 ∈ [5.79, 17.31]`, `U = 0`, `V ∈ [5.79, 17.31]`).
  - `nsga3`: `14/15` (`93.3%`) feasible, mean `hv_rel = 0.659` (only `S5` seed `3` failed: `f4 ∈ [2.94, 14.24]`, `U = 0`, `V ∈ [2.94, 14.24]`).
  - `moead`: `12/15` (`80.0%`) feasible, mean `hv_rel = 0.472` (`S5` seeds `1, 2, 3` all failed: `f4 ∈ [3.27, 25.66]`, `U ∈ [0, 1]`, `V ∈ [3.27, 25.66]`). Note `S4__moead__s1` hit sleep `time_cap` at 1,639 evals after already reaching feasibility (`n_sol = 7, feas_rate = 1.0`).
- **Medium (`M1–M5`, `n ∈ {100, 200}`, `n_var ∈ [2,000, 8,000]`):**
  - All 4 metaheuristics (`15` runs each, `60` total runs): **`0%` feasible (`0/60`)**, `hv_rel = 0.000`, all returning non-empty penalized fallback fronts (`f4 > 0`).
- **Large (`L1–L5`, `n ∈ {300, 500}`, `n_var ∈ [9,000, 20,000]`):**
  - All 4 metaheuristics (`15` runs each, `60` total runs): **`0%` feasible (`0/60`)**, `hv_rel = 0.000`, all returning non-empty penalized fallback fronts (`f4 > 0`).
- **Constructive heuristics & exact baseline:**
  - `list_balance` and `greedy_cost`: **`15/15` (`100%`) feasible** across Small, Medium, and Large.
  - `milp_eps`: **`10/10` (`100%`) feasible** on Small and Medium (`L1–L5` approved `NOT_RUN`).
  - `cp_lex`: `3/5` (`60%`) feasible on Small (`S1, S2, S3`), `0/2` on `S4–S5`, `0/5` on Medium (`cp_lex` returned `0` solutions because its 3-stage lexicographic chains timed out before completing Stage 2).

### 1.2 Quantitative Root-Cause Evidence

Measuring 200 uniform `U(0, 1)` samples decoded by `decode_single` (`x_row.reshape(n, m) >= 0.5 & instance.availability`, per `benchzero/solvers/meta/common.py` lines 35–42) across all 15 instances (`configs/instances.json`) produces:

| ID | Tier | `n` | `m` | `n_var` | `pm = 1/n_var` | Required Density `sum(r)/sum(A)` | Initial Density (`>=0.5`) | Excess Factor | Mean Initial `L_i / c_i` | Mean Initial `f4` | Random Feasible (`0/200`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1` | small | 10 | 3 | 30 | 0.033333 | 0.1481 | 0.4896 | 3.3× | 0.489× | 1.5 | **89 / 200** |
| `S2` | small | 10 | 5 | 50 | 0.020000 | 0.2051 | 0.5090 | 2.5× | 0.603× | 4.3 | **25 / 200** |
| `S3` | small | 25 | 8 | 200 | 0.005000 | 0.1224 | 0.5044 | 4.1× | 1.041× | 80.0 | **0 / 200** |
| `S4` | small | 25 | 12 | 300 | 0.003333 | 0.0824 | 0.4996 | 6.1× | 1.141× | 165.9 | **0 / 200** |
| `S5` | small | 50 | 15 | 750 | 0.001333 | 0.0623 | 0.4998 | 8.0× | 1.788× | 690.3 | **0 / 200** |
| `M1` | medium | 100 | 20 | 2,000 | 0.000500 | 0.0307 | 0.4996 | **16.3×** | 2.980× | 3,150.8 | **0 / 200** |
| `M2` | medium | 100 | 25 | 2,500 | 0.000400 | 0.0420 | 0.4990 | **11.9×** | 2.965× | 3,270.2 | **0 / 200** |
| `M3` | medium | 200 | 25 | 5,000 | 0.000200 | 0.0327 | 0.4996 | **15.3×** | 2.615× | 5,241.3 | **0 / 200** |
| `M4` | medium | 200 | 30 | 6,000 | 0.000167 | 0.0251 | 0.4992 | **19.9×** | 4.196× | 10,749.1 | **0 / 200** |
| `M5` | medium | 200 | 40 | 8,000 | 0.000125 | 0.0315 | 0.5005 | **15.9×** | 3.450× | 7,892.9 | **0 / 200** |
| `L1` | large | 300 | 30 | 9,000 | 0.000111 | 0.0213 | 0.5001 | **23.5×** | 3.690× | 11,618.8 | **0 / 200** |
| `L2` | large | 300 | 35 | 10,500 | 0.000095 | 0.0241 | 0.4999 | **20.7×** | 3.575× | 12,688.4 | **0 / 200** |
| `L3` | large | 500 | 35 | 17,500 | 0.000057 | 0.0157 | 0.5001 | **31.9×** | 5.465× | 38,511.6 | **0 / 200** |
| `L4` | large | 500 | 40 | 20,000 | 0.000050 | 0.0189 | 0.5002 | **26.5×** | 4.858× | 34,351.2 | **0 / 200** |
| `L5` | large | 500 | 40 | 20,000 | 0.000050 | 0.0280 | 0.5003 | **17.9×** | 3.522× | 21,512.3 | **0 / 200** |

Unpacking `X_packed` from the actual saved `.npz` fallback fronts in `results/official_run_4d/raw/` confirms the exact mechanism:

- **Every metaheuristic eliminates `U` rapidly, leaving `f4 = V >> 0`:**
  - `M1/nsga2__s1`: `U = [0, 0]/54`, `V = [91.97, 93.19]`, final active density `0.1831` vs required `0.0307`.
  - `M1/nsga3__s1`: `U = [0, 0]/54`, `V = [171.33, 172.01]`, final density `0.1907` vs `0.0307`.
  - `M1/moead__s1`: `U = [0, 0]/54`, `V = [1029.96, 1056.59]`, final density `0.2958` vs `0.0307`.
  - `M1/saga__s1`: `U = [0, 8]/54`, `V = [0.37, 14.74]`, final density `0.1217` vs `0.0307` (`f4_min = 2.37`!).
  - `L5/nsga2__s1`: `U = [0, 0]/281`, `V = [8326.83, 8334.15]`, final density `0.3025` vs `0.0280`.
  - `L5/moead__s1`: `U = [0, 0]/281`, `V = [15782.69, 16031.73]`, final density `0.4217` vs `0.0280`.
- **Root Causes Identified in Code & Protocol:**
  1. **Unrepaired Dense Initialization (`common.py` lines 35–42, 130; `moead.py` line 79; `saga.py` line 68):** Sampling `x ~ U(0, 1)^(n·m)` and decoding `x >= 0.5` sets expected initial assignment density to `0.50` across all instances, whereas required staffing density scales as `O(1/n)` (`1.57%–4.20%` on Medium/Large). Thus Medium/Large runs start with ~`900–7,875` active assignments when only ~`55–281` are required, putting initial solutions deep inside a severe overload basin (`f4 = 3,151–38,512`).
  2. **Slow Serial Bit-Clearing Under `pm = 1/n_var` & Fixed `E = 30,000` (`common.py` line 129):** With `pop_size = 100` (`300` generations), `PolynomialMutation(prob=1.0, prob_var=1/n_var, eta=20)` perturbs ~`1` coordinate per offspring, and `eta = 20` produces mostly small steps around `x_ij` rather than flipping `> 0.5` to `< 0.5`. Even if *every* generation accepted maximum bit removals, ~`300` generations cannot strip thousands of redundant active bits down to `~2–3%` sparsity, leaving final densities stranded at `0.12–0.42`.
  3. **Operator Differences Explain Cross-Algorithm Ordering (`SA-GA > NSGA-II / NSGA-III > MOEA/D`):**
     - **Why `saga` performs best on `f4` (`100%` Small, `f4_min = 2.37` on `M1`):** `saga.py` lines 143–160 maintain `100` independent weight-indexed individuals with greedy feasibility-first improvement (`if child_cv < cv_i: accept = True`), preserving CV progress monotonically per index without losing genetic diversity across all 100 lineages.
     - **Why `moead` performs worst (`80%` Small, `S5` `0/3`, `f4 = 1,030–16,032` on `M1–L5`):** In `moead.py` lines 119–165, when `delta = 0.9` selects mates from `B[i]` (`T = 20`) and `better()` replaces up to `n_r = 2` neighbors purely because `child_cv < pop_cv[k]`, the lowest-CV solution rapidly overwrites neighbors (`premature cloning`). Subsequent SBX between near-identical parents collapses exploration, stalling `dens` at `0.30–0.42`.
     - **Why `nsga2` & `nsga3` both failed `1/3` seeds on `S5` (`93.3%` Small, `f4 = 92–8,856` on `M1–L5`):** Once the infeasible population converges to similar bit patterns under pure `G`-sorting, SBX maintains clones and single-coordinate PM (`prob_var = 1/750` on `S5`) rarely simultaneously clears an overloaded worker's excess task and preserves task staffing (`U = 0`).
  4. **Verification of `f4`, `G`, and `FeasibleFallbackArchive`:** All inspected mechanisms (`evaluate_batch` in `benchzero/model/objectives.py` lines 183–194, `G = f4 - feas_tol` in `common.py` line 102, and `FeasibleFallbackArchive` in `common.py` lines 155–196) match Decisions **F1**, **F3**, and **A4** verbatim. Thus the `0%` Medium/Large feasibility is a genuine **experimental finding under the current A4 protocol**, NOT an evaluation bug.

### 1.3 Recommendation Requiring Author Approval

- **Do NOT silently inject repair or change initialization into `results/official_run_4d/`**.
- Present two clean scientific paths for author approval:
  - **Path P1-A (Recommended for Paper Fidelity to Protocol A4):** Report the `official_run_4d` `0%` Medium/Large metaheuristic feasibility honestly as a **central negative empirical finding**: under standard dense `U(0, 1)` random initialization and unrepaired penalty-based `f4` search at `E = 30,000`, general-purpose evolutionary operators (`SBX + 1/L PM`) cannot escape capacity-overload basins as problem sparsity drops (`O(1/n)`), making constructive heuristics (`list_balance`, `greedy_cost`) dramatically superior without problem-aware sparse initialization, repair, or warm-starting (directly supporting the paper's existing matheuristic/warm-start recommendation!).
  - **Path P1-B (Optional Controlled Follow-Up Experiment, Separate Directory):** If the author wishes to also demonstrate that warm-starting/sparse initialization rescues metaheuristic feasibility on `M/L`, add an **explicitly separated ablation** (e.g. `results/ablation_sparse_init/` with probability `p0 = mean(r_j)/(n·rho_avail)` or heuristic seeding) clearly labeled as an ablation distinct from the baseline `official_run_4d` benchmark.

---

## 2. Priority 2 — Runtime Reliability Diagnosis

### 2.1 Measured Wall-Clock vs CPU Divergence (`results/official_run_4d/runs_index.csv`)

In `benchzero/solvers/base.py` (lines 288–316), both `runtime_wall_s` (`time.perf_counter()`) and `runtime_cpu_s` (`time.process_time()`) are recorded cleanly, **and** solver timeout loops (`budget_s` in `moead.py` lines 97–116, `saga.py` lines 86–107, `milp_eps.py`, `cp_lex.py`) check **elapsed `time.perf_counter()`** (or SCIP wall/CPU clock) rather than process CPU time.

Across the `230` executed runs in `results/official_run_4d/`:
- `wall_s - cpu_s > 5 s`: **81 runs**
- `wall_s - cpu_s > 15 s`: **52 runs**
- `wall_s - cpu_s > 60 s`: **28 runs**
- `wall_s - cpu_s > 300 s`: **13 runs** (up to **+39,625.94 s (~11 hours)** gap)
- `wall_s - cpu_s < 0 s` (tiny OS timer jitter `<= 0.1 s` or SCIP vs process clock): **7 runs**

**Two Distinct Failure Modes Caused by Host Standby:**

1. **Severe Wall-Clock Inflation (Corrupts Means & Scaling Plots):**
   - `CP model` Small mean `wall = 11,175.83 s` vs **`cpu = 793.04 s`** (`14.1×` inflation, driven by `S4` `37,097.39 s / 7.27 s` and `S5` `15,282.81 s / 850.84 s`).
   - `MOEA/D` Small mean `wall = 2,729.96 s` vs **`cpu = 79.18 s`** (`34.5×` inflation, driven by `S4__moead__s1` `39,633.40 s / 7.47 s`).
   - `MOEA/D` Medium mean `wall = 2,475.36 s` vs **`cpu = 112.16 s`** (`22.1×` inflation, driven by `M5__moead__s2` `35,340.51 s / 8.53 s`).
   - `MIQCP + ε-constraint` Medium mean `wall = 6,409.59 s` vs **`cpu = 2,502.39 s`** (`2.6×` inflation, driven by `M3` `12,072.72 s / 731.39 s` and `M5` `9,174.27 s / 2,094.98 s`).
   - `SA-GA` Large mean `wall = 1,273.91 s` vs **`cpu = 271.29 s`** (`4.7×` inflation, driven by `L4__saga__s1` `14,591.01 s / 117.81 s`).
2. **Premature Wall-Clock `time_cap` Truncation During Standby (Reduces Subproblem/Evaluation Coverage):**
   - `S4__moead__s1`: terminated at `cpu = 7.47 s`, `evals = 1,639 / 30,000` (`n_sol = 7`, feasible `100%`, `wall = 39,633.40 s`).
   - `S4__cp_lex__sNA`: terminated in Stage 0 (`F1`) at `cpu = 7.27 s`, `n_sol = 0` (`wall = 37,097.39 s`).
   - `S5__cp_lex__sNA`: terminated in Stage 1 of Order 2 at `cpu = 850.84 s`, `n_sol = 0` (`wall = 15,282.81 s`).
   - `M5__moead__s2`: terminated at `cpu = 8.53 s`, `evals = 442 / 30,000` (`n_sol = 13`, `wall = 35,340.51 s`).
   - `L4__saga__s1`: terminated at `cpu = 117.81 s`, `evals = 5,778 / 30,000` (`wall = 14,591.01 s`).
   - `M3__milp_eps__sNA`: exhausted `3,600 s` wall-clock cap at `cpu = 731.39 s` -> only `3` solutions returned (`47` points hit `budget_exhausted_before_start` at `wall = 12,072.72 s`).
   - `M5__milp_eps__sNA`: exhausted `3,600 s` wall-clock cap at `cpu = 2,094.98 s` -> only `3` solutions returned (`49` points hit `budget_exhausted_before_start` at `wall = 9,174.27 s`).

### 2.2 Validity of Runtime Comparisons & Rerunning Options

- **Verdict:** Raw `runtime_wall_s` comparisons in `table3_metrics`, `figure2_runtime_vs_n`, `figure3_hv_vs_runtime`, and `stats/runtime_variability.csv` are **NOT scientifically valid** as algorithm-scaling measurements because Windows standby spikes dominate solver runtime differences (e.g., making `MOEA/D` appear `100×` slower than `NSGA-II` on Small/Medium, and `CP model` appear `7×` slower than `MIQCP` on Small when its mean `cpu_time_s` was actually *lower*, `793.04 s` vs `1,551.73 s`!).
- By contrast, **`runtime_cpu_s` scaling across non-truncated solvers behaves smoothly and reliably** (`list_balance` `0.00–0.13 s`, `greedy_cost` `0.00–0.02 s`, `nsga2` `16.1–319.3 s`, `nsga3` `21.1–316.2 s`, `moead` `70.8–266.8 s`, `saga` `60.5–315.7 s` as `n` goes from `10` to `500`).
- **Options Requiring Author Approval:**
  - **Option R2-A (Minimum Required Fix, Zero New Compute):** Update `tables.py` and `figures.py` / `BenchZero.docx` to report **both** `CPU time (s)` (primary valid scaling metric in Figures 2–3 and Table 3) and standby-affected `Wall time (s)` (or exclude standby gaps in discussion while disclosing all 7 standby-truncated runs honestly in Threats to Validity). *Caveat:* `M3` and `M5` `milp_eps` solution counts (`n_sol=3`) and `S4__cp_lex` / `S5__cp_lex` would remain as recorded in `official_run_4d`.
  - **Option R2-B (Full Clean Controlled Timing Rerun in New Directory, e.g. `results/official_run_4d_clean/`):** Disable Windows sleep (`powercfg` / `SetThreadExecutionState` kept awake) and re-run the exact same `e57b6fe` protocol cleanly into a new output directory (`official_run_4d` left 100% untouched). This eliminates both standby wall spikes **and** the 7 premature standby truncations (`M3`/`M5` `milp_eps`, `S4`/`S5` `cp_lex`, `S4`/`M5` `moead`, `L4` `saga`). *(Requires ~5–8 hours uninterrupted runtime + author approval per Strict Restrictions.)*
  - **Option R2-C (Targeted Verification Rerun for Standby-Impacted Timing):** Keep `official_run_4d` as primary, or run `Option R2-B` after completing code/table/figure fixes so both runtime and quality data are free of sleep artifacts.

---

## 3. Priority 3 — Complete Claim Audit of `BenchZero.docx`

Classifications used:
- **ACHIEVED:** Implemented in `benchzero` and supported by verified `official_run_4d/` evidence.
- **IMPLEMENTED BUT NOT DEMONSTRATED:** Functionality exists in code, but current experimental results do not establish the paper's claim.
- **NOT IMPLEMENTED:** Paper describes functionality or analysis that is absent in the codebase/experiments.
- **CONTRADICTED BY RESULTS:** Actual verified `official_run_4d/` outputs or source code directly refute the statement in `BenchZero.docx`.
- **REQUIRES CLARIFICATION:** Ambiguous, corrupted, internally contradictory, or mathematically sloppy wording needing correction.

### 3.1 Section-by-Section Claim Audit Table

| # | Manuscript Location & Claim (`BenchZero.docx`) | Classification | Evidence from Codebase / `official_run_4d` |
|---|---|---|---|
| **C1** | **Abstract / §1 (P008, P013):** Exact solvers achieve highest HV on small instances (`HV = 0.93` on Small, `0.81` on Medium), suffer exponential runtimes. | **CONTRADICTED BY RESULTS** (numbers) / **ACHIEVED** (Small exact supremacy for `milp_eps`) | `milp_eps` achieves highest Small HV (`0.909`, not `0.93`), `0.545` on Medium (not `0.81`, where `List-Balance = 0.868` beats it!). `cp_lex` achieves only `0.258` on Small and `0.000` on Medium (`0/5` feasible chains finished). |
| **C2** | **Abstract / Table 3 / §6 (P008, P149, P157, P165, P177, P185):** NSGA-III attains best runtime-quality trade-off on Medium/Large (`HV = 0.84` Medium, `0.79` Large), beats heuristics, and outperforms NSGA-II by **6.1%** average HV while reducing runtime variance. | **CONTRADICTED BY RESULTS** | In `official_run_4d`, NSGA-III gets **`0.000` HV (`0%` feasibility)** on Medium and Large. Across the 4 valid Small instances (`S1–S4`), NSGA-III performs **worse** than NSGA-II on average (**`-3.219%`** mean, **`-3.584%`** median, better on only `1/4` instances: `S4`). Mean rank is `5.03` (NSGA-III) vs `4.77` (NSGA-II) vs `2.33` (`List-Balance`). Runtime std on Small is `7.50 s` (NSGA-III) vs `6.23 s` (NSGA-II). |
| **C3** | **Abstract / Table 3 / §6 (P008, P149, P155, P177, P185):** Constructive heuristics have the worst Pareto approximation (`HV <= 0.52`, Table 4 ranks `7.05` & `7.60`) and are only useful for seeding. | **CONTRADICTED BY RESULTS** | `List-Balance` achieves **`HV = 0.692` (Small), `0.868` (Medium), `0.756` (Large)**, `100%` feasibility, and **Rank #1 overall (`mean_rank = 2.33`)**, significantly outperforming `MOEA/D` (`5.70`) and `CP model` (`6.17`). `Greedy-Cost` ranks #3 (`3.80`), beating all 4 metaheuristics in overall rank due to `100%` `M/L` feasibility! |
| **C4** | **Abstract / §5 / §6 (P008, P168–P174, Table 4):** Friedman test yields `χ² = 41.7, p < 0.001`, Nemenyi `CD = 2.02`; NSGA-III (`2.35`) & MOEA/D (`2.95`) significantly beat heuristics (`7.05, 7.60`). Also `[P171]` says only 10 Small/Medium instances were ranked while simultaneously assigning exact worst rank on non-finished instances. | **CONTRADICTED BY RESULTS** & **REQUIRES CLARIFICATION** | Measured `official_run_4d`: `χ² = 38.583, df = 7, p = 2.347e-06`, `F_F = 8.133, p = 8.828e-08`, Nemenyi `CD = 2.711`. Actual mean ranks: `List-Balance (2.33)`, `MIQCP+ε (3.17)`, `Greedy-Cost (3.80)`, `NSGA-II (4.77)`, `NSGA-III (5.03)`, `SA-GA (5.03)`, `MOEA/D (5.70)`, `CP model (6.17)`. `[P171]` contradicts itself ("Only the 10 instances... were ranked" vs imputation across 15 instances + Sensitivity S1 `N=10`). |
| **C5** | **§1 / §3 / §4 (P016, P046–P055, P088, P090–P091):** Formal 4-objective WAP model (`f1, f2, f3, f4`), layered architecture (`solve(instance, budget)`), uniform rescoring, 4 indicators (`HV, IGD+, ε+, Δ`), Friedman/Nemenyi pipeline. | **ACHIEVED** | All implemented cleanly in `benchzero/model/`, `benchzero/solvers/`, `benchzero/metrics/`, `benchzero/stats/`, and verified (`verify` exited `0`, 232 tests pass). Note minor typo in `P026`: `"BenchmarkZero's"`, `P090`: `"Solver, the Optimizer and the Evaluator"` repeated sentence, and `P018`: `"The 3 is an experimental protocol"`. |
| **C6** | **§2.2 / Table 2 / §3 / §4 (P073, P078–P084, P090, Table 2 R01):** Calls the exact scalarization solver `MILP+ε-con.` (augmented MILP over Eq. 8 with `1 <= δ`? Wait `P083` says `δ, <= 1` and linear `f2`) and guarantees `"Optimal / proven bound"`. | **CONTRADICTED BY RESULTS** / **REQUIRES CLARIFICATION** | Because Decision **F5.A / M2** requires exact quadratic/conic population standard deviation `f2` (`ddof=0`), `milp_eps.py` solves an **MIQCP/SOCP** via **SCIP (`pyscipopt 6.3.0`, SCIP 10.0)**, NOT linear MILP. Note also SCIP 10.0 solves 2 objectives constrained (`ε2, ε3`) over feasible `f4 = 0` (`3` continuous/integer objectives, NOT `ε2, ε3, ε4, ε4.33` as garbled in `P079–P080`), uses direct normalized payoff bounds (no global optimality claim for the full continuous Pareto front—only point-level MIQCP optimality/gap within each `ε`-point). |
| **C7** | **§3 Sets & Variables (P038–P044, Eq. 1):** Garbled notation (`𝑀𝑖 resources`, `machine`, `ρ_i` hourly cost vs `c_i` cost per hour, `x_ij = 2 if NOT assigned`, `w_ij` etc.). | **REQUIRES CLARIFICATION** (PDF-to-DOCX corruption & Author Decision #1, #2) | Code uses `x_ij ∈ {0, 1}`, worker availability `A_ij ∈ {0,1}`, capacity `c_i` (hours), hourly wage `ρ_i`, skill vector `s_i ∈ [0,1]^K`, task demand `d_j ∈ [0,1]^K`, duration `h_j` (hours), staffing `r_j ∈ Z>0`. Manuscript `P038–P044` and `Eq. (1)` must be completely cleaned up per Author Decisions 1–2. |
| **C8** | **§3 Eq. (5) & P054–P056:** Defines `f4` as `U(X) + λ V(X)` (`λ > 0`), mentions `"over/under-staffing, or consecutive-shift fatigue"` and leaves `λ` unspecified. | **REQUIRES CLARIFICATION** (Decision F3) | Implementation fixes `λ = 1.0` (`configs/experiment.json`, approved F3/A1) and intentionally omits over-staffing and fatigue penalties (`U` under-staffing + `V` capacity overload only). Mention of over-staffing/fatigue in `P054` must be removed or moved explicitly to Future Work. |
| **C9** | **§3 Constraints C3 (P061):** `Σ_i x_ij >= r_min`. | **REQUIRES CLARIFICATION** (Author Decision #3) | Implementation & C3 require task-specific `r_j`, not `r_min`. Equation numbering `(5)-(7)` vs `(6)` vs `(9)` in `P059–P075` is broken/misnumbered (`f4` is Eq. 5 while `P063` writes `- (6)`). |
| **C10** | **§3 NP-Hardness Proof Sketch (P074–P075):** Claims WAP with `h_j = 1 ∀j` reduces from Generalized Assignment Problem (GAP) with cardinality constraints (`set-covering/set-partitioning`). | **NOT IMPLEMENTED / MATHEMATICALLY INVALID** (Author Decision #4) | With unit duration `h_j = 1`, zero `f2, f3, f4`, and `c_i >= 0` integer capacities, feasibility & cost minimization reduce to minimum-cost b-matching / network flow in **polynomial time**, NOT NP-hard! A valid reduction (e.g., from **PARTITION** or **3-PARTITION** / knapsack capacity packing with heterogeneous `h_j` and equal unit costs, OR **minimum-cost multi-skill cover**) must replace `P075` with a complete proof before claiming NP-hardness. |
| **C11** | **§4.4 Instance Generator (P096) & §5.1 Benchmark Instances (P108–P110):** Claims `n ∈ {10, 25, 50, 100, 200, 300, 500}`, `m = 3, ..., 40`, `K = 5`, `3` random seeds, `15` instances (5 per regime). | **ACHIEVED** (values match `configs/instances.json`), **REQUIRES CLARIFICATION** (exact wording/punctuation `n > The 200`, `workers.` dangling, exact deterministic vs stochastic seeding: 1 deterministic run for `milp_eps, cp_lex, greedy_cost, list_balance`; 3 seeds `1, 2, 3` for metaheuristics). | Verified in `configs/instances.json` (`n ∈ {10,25,50,100,200,300,500}`, `m ∈ [3,40]`, `K=5`, `rho_avail ∈ [0.5, 0.9]`). Deterministic solvers run once (`sNA`); stochastic solvers run with 3 seeds (`1,2,3`). |
| **C12** | **§4.5 Evaluation Indicators (P102–P117, Eq. 9–12):** Claims reference set `R` is union over all solvers; formulas include 4D HV, IGD+ (with broken typesetting `1 sum min d+` missing `1/|R|`), `I_eps+` (broken `max T`, `min T`), Spread `Δ` (euclidean `δ_i` + `δ_f, δ_l`?). | **ACHIEVED** (4D HV, IGD+, `ε+`, `Δ` implemented cleanly in `benchzero/metrics/`), **REQUIRES CLARIFICATION** (`P102` ambiguity about per-instance reference front `R_I`, `P108/P113` mangled OMML formatting, plus fallback fronts `f4 > 0` obtain `HV = 0.0` while IGD+/`ε+` measure distance to the feasible `f4 = 0` reference front `R_I`). | Verified in `benchzero/metrics/`; `R_I` is computed **per instance** using **feasible** non-dominated solutions (so infeasible fallback fronts yield `hv_rel = 0.0` and large `IGD+, ε+`). Equations 9–11 need clean re-typesetting. |
| **C13** | **§4.6 Statistical Validation (P119–P123, Eq. 13–14):** Uses wrong Friedman formula `χ²_F = 12N / (k + 1) [...]` (missing `k` in denominator `k(k+1)` and omitting tie correction `C`). | **CONTRADICTED BY IMPLEMENTATION / INVALID MATH** (Author Decision #5) | `benchzero/stats/friedman.py` (lines 76, 82, 103) correctly implements `12N / (k(k+1))` **with** tie correction `C = 1 - T / (N k (k^2 - 1))` and Iman-Davenport `F_F`, verified against `scipy.stats.friedmanchisquare`. `Eq. (13)` in `BenchZero.docx` must be fixed. |
| **C14** | **§4.7 Algorithm 1 & §5.3 Payoff Normalization (P125–P144):** States HV normalized to `[0, 1]` using `"lower/upper bounds of the payoff-table"`, and references `Eq. 15` / `Eq. 16` and `IGD+ is computed using Algorithm 1`. | **REQUIRES CLARIFICATION** / **CONTRADICTED BY CODE** (Author Decision #9) | `benchzero/metrics/normalization.py` normalizes metrics across the **empirical per-instance reference front `R_I` bounds** (ideal/nadir of observed feasible union `R_I`, with `+0.1` HV reference margin), NOT an exact payoff table (which is unavailable on Large instances where exact solvers do not run!). Reference numbers `Eq. 15/16` are wrong, and `"IGD+ using Algorithm 1"` is nonsensical text. |
| **C15** | **§5.2 Solver Configuration & Hardware (P142):** `"3,600 s wall-clock cutoff per ε-constraint grid point"`, `"allotted equal wall-clock budget of 600 s on medium/large instances"` (contradicted by Small also using 600 s in `experiment.json`!), `"16-core / 64 GB RAM workstation"`, `"population size 100, 300 generations"`, `"p_m = 1/L"`. | **CONTRADICTED BY CONFIG & RUN** (budget wording, hardware, standby) | `configs/experiment.json` & F4 use a **shared `3,600 s` total budget per instance** for `milp_eps` & `cp_lex` (7×7 grid = 49 points + 3 payoff = 52 subproblems), and `600 s` / `E = 30,000` for metaheuristics across **all** regimes (`S, M, L`). Hardware is **10 physical cores / 12 logical processors** (Windows host), NOT 16-core / 64 GB RAM (must check RAM cleanly via WMI before revising `BenchZero.docx`). `pymoo` `N=100, E=30,000` (`P=100` Riesz s-energy for NSGA-III & MOEA/D) IS implemented as claimed! |
| **C16** | **§6 Runtime Scalability & Figure 2–5 Claims (P153–P165):** Exact solver hits 3,600 s at `n ≈ 250`; metaheuristics scale almost linearly; Figure 4 shows `100`-worker (`M1`) front where NSGA-III is visually close to exact front with denser low-cost coverage. | **CONTRADICTED BY RESULTS** | (1) `milp_eps` already hits the 3,600 s budget starting at `S2` (`n = 10, m = 5`) for grid points and `M1` (`n = 100`) overall (`M1–M5` all hit `time_limit`, `3–20` points). `cp_lex` fails to complete a chain already by `S4` (`n = 25, m = 12`). (2) `official_run_4d` raw `wall_s` curves in Figure 2 & 3 are corrupted by Windows standby; CPU scaling is near-linear for metaheuristics (`~16 s -> ~319 s`). (3) In `official_run_4d` Figure 4 (`M1`), all 4 metaheuristics have **`f4 > 0`** (labeled `(f4 > 0)`), while `List-Balance` and `Greedy-Cost` each show a single `f4 = 0` point alongside `milp_eps`! |
| **C17** | **§2.4 Table 1 (Split across Table 0 & Table 1) & References (P189–P209):** Table 1 split into two broken tables with blank citation names and missing symbols; References `[2, 4, 6, 7, 8, 9, 10, 13, 15, 16, 17, 18, 19, 20]` lack author lists, `[15]` (`arXiv:2505.20881`) is uncited in text, and embedded Figs 2–5 are absent from `.docx` (`inline_shapes = 1`). | **NOT IMPLEMENTED / EDITORIAL DEFECT** | Structural DOCX repair needed: merge Table 0+1, complete bibliographic author lists, remove or cite `[15]`, check `[1–20]` accuracy, fix corrupted prose/equations, and embed updated Figures 2–5. |
| **C18** | **§8 Conclusion (`P185`) Future Work vs Paper Narrative:** Recommends heuristics mainly as warm-starters and predicts exact useful up to 50–100 workers. | **IMPLEMENTED BUT NOT DEMONSTRATED** (heuristic warm-start not tested) / **REQUIRES REVISION** | Actual 4D evidence shows the opposite naive outcome: **unrepaired metaheuristics fail (`0%` feasible) on `n >= 100`, leaving `List-Balance` and `Greedy-Cost` as the best `M/L` methods overall**, while `MIQCP+ε` returns partial feasible fronts up to `n = 200` within `3,600 s` (losing optimality proofs on `M1–M5`). |

---

## 4. Priority 4 — Figures, Tables, and Statistical Pipeline Audit

Inspecting `benchzero/reporting/figures.py`, `benchzero/reporting/tables.py`, `benchzero/reporting/report.py`, `benchzero/solvers/registry.py`, `benchzero/stats/friedman.py`, `benchzero/stats/analysis.py`, and `results/official_run_4d/`:

1. **`figures.py` Line 21 & `registry.py` Line 28 — Stale `"MILP + ε-constraint"` Display Label:**
   - `tables.py` (`TABLE2_DATA`) correctly uses `"MIQCP + ε-constraint"`, whereas `figures.py` line 21 (`SOLVER_DISPLAY["milp_eps"]`) and `registry.py` line 28 (`DISPLAY_NAMES["milp_eps"]`) still say `"MILP + ε-constraint"`. As a result, all four generated plots (`figure2_runtime_vs_n`, `figure3_hv_vs_runtime`, `figure4_front_projections`, `figure5_cd_diagram`) display `"MILP + ε-constraint"`!
2. **`figures.py` Lines 335–352 (`figure5_cd_diagram.png`) — Overlapping Algorithm Labels:**
   - In `official_run_4d`, sorted ranks are `list_balance (2.33)` [`idx=0`], `milp_eps (3.17)` [`idx=1`], `greedy_cost (3.80)` [`idx=2`], `nsga2 (4.77)` [`idx=3`], `nsga3 (5.03)` [`idx=4`], `saga (5.03)` [`idx=5`], `moead (5.70)` [`idx=6`], `cp_lex (6.17)` [`idx=7`].
   - Alternating `idx % 2` places `NSGA-II (4.77)` (`idx=3`) and `SA-GA (5.03)` (`idx=5`) on the **exact same vertical row** (`line_bot = 0.40`) separated by only `0.26` rank units, causing horizontal text overlap, while `NSGA-III (5.03)` (`idx=4`) shares exact `x = 5.033` directly above `SA-GA (5.03)`. Grouping tied/close labels or staggering vertical/horizontal leader offsets will eliminate all collisions.
3. **`figures.py` Lines 92 & 153 & `tables.py` Lines 224 & 303 — Standby-Inflated Wall Runtimes:**
   - `figure2_runtime_vs_n`, `figure3_hv_vs_runtime`, `table3_metrics`, and `stats/runtime_variability.csv` use `runtime_wall_s`, which includes multi-hour host standby sleeps (`39,633 s` on `S4__moead__s1`, `37,097 s` on `S4__cp_lex__sNA`, etc.).
4. **`tables.py` Lines 58, 250–306 & `paper_tables/table3_metrics.tex`:**
   - `TABLE2_DATA["greedy_cost"]["mechanism"]` claims `"Cost-minimizing greedy assignment with least-loaded tie breaking"`, but `greedy_cost.py` line 54 actually sorts by `(float(instance.cost[i]), i)` (no load tie-breaking!).
   - `table3_metrics.md` / `.tex` footnote only explains `'—'` as `"solvers not executed in the respective regime (Decision D12)"`, whereas `CP model` on Medium (`Feas. = 0.0%`, executed!) also prints `—` for `IGD+`, `ε+`, and `Spread Δ` because `n_feasible = 0` produced `NaN` distance metrics (unlike metaheuristics, which received fallback distances).
   - `paper_tables/table3_metrics.tex` and `table2_solvers.tex` emit unescaped Unicode `ε` and `—` (`MIQCP + ε-constraint`, `—`) instead of pure LaTeX `$\epsilon$` / `---`, and `paper_tables/table3_metrics.tex` uses raw large fallback values (`18043.037`) without explaining `f4 > 0` distance inflation.
5. **`metrics_by_instance_solver.csv` + `analysis.py` Line 498 (`n_imputed_cells = 0` & Rank `5.5` Tie on `L1–L5`):**
   - On `L1–L5`, `not_run` exact solvers (`milp_eps`, `cp_lex`) have `hv_rel = 0.0` (instead of `NaN`) in `metrics_by_instance_solver.csv`. Consequently, `analysis.py` reports `n_imputed_cells = 0` in `report.md` (contradicting Table 4's note that exact solvers on `L1–L5` were assigned worst rank!), and `compute_ranks` ties the unexecuted exact solvers (`0.0`) with the four `0%`-feasible metaheuristics (`0.0`) at rank **`5.5`** (`(3+4+5+6+7+8)/6`) rather than placing unexecuted `NOT_RUN` cells at worst rank **`7.5`** (`NaN`) — Note: under Decision D12 (`worst rank = tied lowest performance = 0.0 HV`), tying with `0.0 HV` metaheuristics happens automatically when `0.0` is used, OR `NaN` places `NOT_RUN` strictly last (`7.5`). Wait: this affects exact numerical mean ranks (`list_balance` unchanged `2.33`, `greedy_cost` unchanged `3.80`, whereas `milp_eps/cp_lex` vs metaheuristics shift if `NaN` is used instead of `0.0`). Because `stats_summary.json` is already in `official_run_4d`, either keep the rank rule consistent (`0.0` HV -> `5.5` rank tie, and fix the misleading `"Number of imputed cells: 0"` label in `report.md`) OR seek explicit approval before changing `hv_rel` imputation logic!
6. **`stats/friedman.py` Lines 110–114, 136 — Supplementary `metric` Label & `scipy_agreement = False`:**
   - `supplementary_igd_plus.json` and `supplementary_eps_plus.json` both contain `"friedman": {"metric": "hv_rel", ..., "scipy_agreement": false}` because `friedman_test()` hardcodes `"metric": "hv_rel"` regardless of the input metric and passes `H` containing `17` `NaN`s (`cp_lex` `S4–S5, M1–M5`, plus exact `L1–L5`) directly to `scipy.stats.friedmanchisquare(*columns)`, which returns `(nan, nan)` whenever any `NaN` is present.

---

## 5. Structured Readiness Summary (Items 1–6 Required Before Any Edits)

### 1. What Is Already Complete
- Full 4D implementation (`f1, f2, f3, f4`, raw `Eq. 5` with `λ = 1.0`, exact SCIP 10.0 MIQCP/SOCP for `f2` (`ddof=0`) via `pyscipopt 6.3.0`, single-threaded solvers `threads=1`, `randomseedshift=0`, 4D hypervolume / IGD+ / `ε+` / spread, per-instance reference fronts, tie-corrected Friedman + Iman-Davenport + Nemenyi + S1/S2).
- `232` unit/integration tests passing against HEAD `e57b6fe`.
- Official 15-instance 4D sequential benchmark stored immutably in `results/official_run_4d/` (`240` records: `230` executed, `10` approved `NOT_RUN`, `0` errors) and independently verified (`benchzero verify` exited `0`).
- Execution provenance report saved at `reports/official_4d_benchmark_execution_report.md` and readiness audit saved at `reports/publication_readiness_audit.md`.

### 2. What Is Genuinely Remaining
1. Resolve/approve how runtime standby (`Option R2-A` vs `R2-B`) and `0%` Medium/Large metaheuristic feasibility (`Option P1-A` vs optional `P1-B` ablation) are handled scientifically.
2. Fix the verified code defects in reporting & stats labels (`figures.py`, `registry.py`, `tables.py`, `friedman.py`, `report.py`, and decide `n_imputed_cells` / `NOT_RUN` rank rule).
3. Author/verify a mathematically rigorous **NP-hardness proof** replacing the broken unit-duration GAP sketch in `BenchZero.docx` §3 (Author Decision #4).
4. Determine exact host RAM (so `BenchZero.docx` Hardware reflects real `10 physical / 12 logical cores` + actual RAM instead of `16-core / 64 GB`).
5. Complete bibliographic metadata (`[2, 4, 6–10, 13, 15–20]`) and audit reference citations in `BenchZero.docx`.
6. Regenerate publication tables and Figures 2–5 cleanly, then rewrite/repair `BenchZero.docx` completely (prose, math, Table 0+1 merge, Tables 2–4, Figures 2–5 embedding, verified 4D results, Limitations/Discussion).
7. Run final tests, verify immutable `official_run_4d` (or new clean-timing run), verify manuscript traceability, and commit cleanly on `align-4d-paper`.

### 3. Problems Discovered (Summary with Evidence Locations)
1. **Unrepaired `U(0,1) >= 0.5` Initialization + `1/n_var` PM:** Causes `12×–32×` over-assignment at initialization (`f4 = 3,151–38,512`), `0%` metaheuristic feasibility on `M1–M5` & `L1–L5` (`common.py:35-42, 128-130`, `runs_index.csv`, `raw/*/*.npz`).
2. **Windows Standby Wall-Clock Inflation & Early `time_cap`:** `52` runs have `wall - cpu > 15 s` (`S4__moead__s1` `39,633 s` wall / `7.47 s` CPU), and `7` runs hit `time_limit` prematurely during standby (`runs_index.csv`, `base.py:288-316`).
3. **`BenchZero.docx` Disconnected from 4D Reality:** Outdated/contradicted 3D/fabricated numbers (`HV = 0.84/0.79`, `NSGA-III +6.1%`, `χ² = 41.7, CD = 2.02`, `Rank 1=MILP, 2=NSGA-III`), invalid GAP proof (`P075`), wrong Friedman `12N/(k+1)` (`P120`), garbled PDF-to-DOCX math/notation (`P038-P044`, `P059-P084`, `P108-P113`), wrong hardware/budget (`P142`), missing Figs 2–5 (`inline_shapes = 1`), incomplete refs (`P189-P209`), split Table 1 (`Tables 0-1`).
4. **Reporting & Figure Defects:** `"MILP + ε-constraint"` in `figures.py:21` & `registry.py:28`; Figure 5 label collisions (`figures.py:335-352`); inaccurate `greedy_cost` wording (`tables.py:58` vs `greedy_cost.py:54`); raw Unicode in `.tex` (`table3_metrics.tex`); misleading `n_imputed_cells: 0` (`report.py:118` + `analysis.py:498`); supplementary Friedman `"metric": "hv_rel"` & `scipy_agreement: false` (`friedman.py:110-136`).

### 4. Proposed Changes
- **Code fixes (non-algorithmic reporting/stats):**
  - Update `figures.py` (`SOLVER_DISPLAY["milp_eps"] = "MIQCP + ε-constraint"`, clean CD diagram label offsets without overlap, support plotting `runtime_cpu_s` cleanly alongside or instead of standby-corrupted `runtime_wall_s`).
  - Update `registry.py` (`DISPLAY_NAMES["milp_eps"] = "MIQCP + ε-constraint"`).
  - Update `tables.py` (accurate `greedy_cost` mechanism string, clarify `—` for both `NOT_RUN` and `n_feasible=0`, pure LaTeX escaping for `ε` and `—`, report CPU time cleanly).
  - Update `friedman.py` and `analysis.py` (`metric` parameter passed into `friedman_test`, handle `NaN` rows cleanly before SciPy cross-check or report `scipy_agreement` on complete-case / imputed ranks accurately, fix `n_imputed_cells` counting `not_run` cells).
- **Manuscript overhaul (`BenchZero.docx`):**
  - Fix all notation, equations (`Eq. 1–14`), constraints (`C3` `r_j`), valid **PARTITION / 3-PARTITION** NP-hardness proof, corrected Friedman equation (`12N/(k(k+1))` + tie correction), true protocol (`shared 3,600 s exact budget`, `600 s / 30,000 evals` across all tiers, single-threaded SCIP MIQCP/SOCP & CP-SAT, actual workstation specs).
  - Merge Table 1, verify & complete References `[1–20]`, replace Tables 2–4 and prose numbers with exact verified 4D results, honestly present the `M/L` metaheuristic feasibility failure and `List-Balance` rank #1 result, explain `cp_lex` chaining timeouts, disclose fallback `f4 > 0` distance behavior, and embed regenerated Figures 2–5.

### 5. Changes Requiring Explicit Author Approval Before Proceeding
1. **Runtime Timing Decision (`R2-A` vs `R2-B`):** Do you approve keeping `results/official_run_4d/` as the sole benchmark dataset and reporting `runtime_cpu_s` as the primary valid runtime metric (`Option R2-A`), OR do you authorize running a new uninterrupted, sleep-disabled controlled timing benchmark into a separate directory such as `results/official_run_4d_clean/` (`Option R2-B`, ~5–8 hours wall time)?
2. **Metaheuristic Feasibility Scope (`P1-A` vs `P1-B`):** Confirm `Option P1-A` (keep A4 unrepaired protocol as the main official experiment and report `0%` Medium/Large feasibility as a core negative empirical finding) — and decide whether you also want an optional separate sparse-initialization/heuristic-seeded ablation (`Option P1-B`) in its own directory, or leave that to Future Work.
3. **`NOT_RUN` Rank Handling (`5.5` vs `7.5` on `L1–L5`):** Confirm whether to retain `hv_rel = 0.0` for `NOT_RUN` exact solvers on `L1–L5` (tying them with `0.0`-HV metaheuristics at rank `5.5` while fixing the `n_imputed_cells` metadata count) OR treat `NOT_RUN` strictly as `NaN` ranked last (`7.5`, shifting exact/metaheuristic mean ranks slightly while keeping `List-Balance` #1).
4. **NP-Hardness Reduction Selection (Author Decision #4):** Approve replacing the invalid unit-duration GAP sketch with a complete, rigorous proof reducing from **PARTITION** (or **3-PARTITION**) to single-cost / zero-mismatch feasible `WAP` with heterogeneous `h_j` (capacity packing across workers).
5. **Manuscript & Bibliography Details:** Approve regenerating reporting tables/figures from `results/official_run_4d` (preserving `raw/`, `manifest.json`, and `integrity.json` untouched — or writing regenerated figures/tables to `reports/` / rerun `report` command after approval) and provide/confirm any missing full author/venue details for references `[2, 4, 6–10, 13, 15–20]` if you have exact bibliographic records (otherwise we will verify publicly available metadata before inserting).

### 6. Recommended Order of Work (After Author Approval)
1. Confirm author decisions on Items 1–4 above (especially `R2-A` vs `R2-B` and `P1-A` vs `P1-B`, and whether `NOT_RUN` stays `0.0` vs `NaN`).
2. Inspect host RAM & complete verified metadata for References `[1–20]`; draft & verify the rigorous **PARTITION / 3-PARTITION** NP-hardness proof.
3. Implement approved reporting/figure/stats code fixes (`figures.py`, `registry.py`, `tables.py`, `friedman.py`, `analysis.py`, `report.py`) + unit tests; run `pytest` (`232+` tests passing).
4. *(If `R2-B` and/or `P1-B` approved)* Run the controlled sleep-disabled benchmark / ablation into its separate directory and verify it with `benchzero verify`.
5. Regenerate figures and publication tables cleanly (without tampering with immutable raw files or `results/official_run/`).
6. Revise `BenchZero.docx` completely (text, OMML equations, Table 1–4, Figures 2–5, statistical reporting, limitations, bibliography).
7. Execute final consistency check across code, official data, tables, figures, manuscript, and git state on `align-4d-paper`.
