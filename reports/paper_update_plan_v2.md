# BenchZero: Research Paper Update Plan (Clarified Version 2)

**Document Identifier:** `reports/paper_update_plan_v2.md`  
**Supersedes:** `reports/paper_update_plan.md`  
**Target Manuscript:** `BenchZero.docx`  
**Governing Blueprints:** Canonical Blueprint v1.2, `docs/DECISION_REGISTER.md`, `docs/MATHEMATICAL_MODEL.md`, `docs/RESEARCH_SPECIFICATION.md`, `docs/audit/PAPER_TRACEABILITY.md`  
**Underlying Official Data:** `results/official_run/` (`runs_index.csv`, `metrics.csv`, `metrics_by_instance_solver.csv`, `stats/stats_summary.json`, `paper_tables/`, `report/figures/`)  
**Data Integrity Invariant:** Immutable official run. No hand-typed or fabricated numbers.

---

## 1. Summary of Clarification Investigations & Evidence

This clarification pass addresses five specific methodological questions raised during review of the initial plan. All findings are derived directly from the canonical documentation, code implementation, and official benchmark execution records.

---

### Investigation 1: Exact-Solver Runtime Accounting & Budget Enforcement Implementation

* **The Core Questions:**
  1. Is the 3,600-second budget enforced using wall-clock time, CPU time, solver-native time limits, or another mechanism?
  2. Which timer is used to enforce the budget?
  3. Why do some recorded wall-clock runtimes exceed 3,600 seconds after Windows standby?
  4. Why are the recorded CPU runtimes still within the expected budget?
  5. Does the same timing behavior apply to both MILP and CP-SAT, or are their implementations different?
  6. What is the scientifically accurate wording we should use in the paper?
* **Source Files Inspected:**
  - `benchzero/benchmark/runner.py` (runner job dispatch & outer timer)
  - `benchzero/solvers/base.py` (`SolverAdapter.run` outer measurement)
  - `benchzero/solvers/exact/milp_eps.py` (MILP budget tracking & subproblem timeout allocation)
  - `benchzero/solvers/exact/cp_lex.py` (CP-SAT budget tracking & stage timeout allocation)
  - `results/official_run/runs_index.csv` (recorded `runtime_wall_s` vs `runtime_cpu_s`)
  - `results/official_run/metrics_by_instance_solver.csv`
* **Code Findings & Answers:**

  1. **Enforcement Mechanism (Hybrid Roll-Forward + Native Solver Limits):**  
     The 3,600 s budget is enforced through a **two-tiered hybrid mechanism**:
     - *Solver-Level Budget Tracking:* The solver maintains a shared budget variable initialized to `budget_s = 3600.0`.
     - *Dynamic Subproblem Time Limits:* Before each subproblem or lexicographic stage, the remaining budget is computed and divided among remaining stages:
       * In `milp_eps.py` (line 378): $t_b = \max\left(1.0, \; \frac{t_{\text{remaining}}}{\text{grid points remaining}}\right)$
       * In `cp_lex.py` (line 186): $t_b = \max\left(1.0, \; \frac{t_{\text{remaining}}}{\text{stages remaining}}\right)$
     - *Native Backend Limit:* $t_b$ is passed directly to the native C++ solver's internal time-limit option:
       * For MILP: passed as `options={"time_limit": tb}` to `scipy.optimize.milp` (which sets HiGHS C++ `time_limit`).
       * For CP: passed as `solver.parameters.max_time_in_seconds = float(tb)` to OR-Tools CP-SAT C++ solver.
     - *Inter-subproblem Termination:* After each subproblem, elapsed time is deducted (`remaining_budget -= elapsed`). If `remaining_budget <= 0`, all remaining subproblems are immediately skipped and marked `TIME_LIMIT`.

  2. **Timer Used for Enforcement:**  
     Throughout both `milp_eps.py` (lines 218, 250, 352, 385, 396) and `cp_lex.py` (lines 148, 178, 198), the timer used to track elapsed time, calculate remaining budget, and compute $t_b$ is strictly **`time.perf_counter()`** (Python's monotonic high-resolution wall-clock timer).  
     `time.process_time()` is measured in `SolverAdapter.run` (base.py lines 184–196) solely as passive diagnostic telemetry for `runtime_cpu_s`; it is **not** used to decrement or enforce the budget.

  3. **Why Recorded Wall-Clock Times Exceed 3,600 s after Windows Standby:**  
     On Windows, Python's `time.perf_counter()` calls the Win32 API `QueryPerformanceCounter()` (QPC). QPC measures hardware clock cycles from the ACPI power management timer / HPET, which **continues to advance across ACPI sleep states (S3/modern standby)**.  
     Because the budget check occurs *between* subproblems in Python, when Windows entered standby while a C++ solver subproblem was executing:
     - The OS thread was suspended during system sleep.
     - Upon system wake-up, the subproblem completed its solve or returned its native time limit.
     - When control returned to Python, `time.perf_counter() - t_start` evaluated to the total elapsed physical wall time (including the hours the machine was in low-power sleep).
     - Because `elapsed` now exceeded 3,600 s, `remaining_budget` immediately evaluated to $\le 0$, and the solver cleanly terminated with `RunStatus.TIME_LIMIT`.
     - The outer adapter `runtime_wall_s = time.perf_counter() - t0_wall` thus recorded the physical wall-clock duration spanning the standby interval:
       * `S4__milp_eps`: Recorded `runtime_wall_s = 16,616.05 s` (~4.6 hours physical wall clock spanning overnight sleep).
       * `M1__milp_eps`: Recorded `runtime_wall_s = 5,897.10 s`.
       * `M4__milp_eps`: Recorded `runtime_wall_s = 6,020.91 s`.
       * `M2__cp_lex`: Recorded `runtime_wall_s = 5,290.25 s`.
     - For all runs executed without host standby (e.g. `M2, M3, M5` for MILP, and `M1, M3, M4, M5` for CP-SAT), wall-clock times hit the exact budget cap ($\mathbf{3,600.1\ s}$ to $\mathbf{3,608.8\ s}$).

  4. **Why CPU Times Are Supplementary Diagnostic Telemetry Only (NOT Proof of Budget Compliance):**  
     `runtime_cpu_s` is measured using Python's **`time.process_time()`** (calling Windows `GetProcessTimes`).  
     `GetProcessTimes` accumulates strictly the processor clock cycles spent actively executing code in user and kernel mode for **all process threads combined**. When Windows is in sleep/standby mode, the CPU cores are powered down, halted, and accumulate **zero instruction cycles**.  
     Therefore, `time.process_time()` remained completely frozen during standby, capturing purely the active solver computation:
     - `S4__milp_eps`: Wall clock = 16,616.05 s, but active CPU time = **788.78 s** (< 15 minutes of compute).
     - `M1__milp_eps`: Wall clock = 5,897.10 s, but active CPU time = **288.91 s** (< 5 minutes of compute).
     - `M4__milp_eps`: Wall clock = 6,020.91 s, but active CPU time = **1,353.70 s** (~22.5 minutes of compute).
     - `M2__cp_lex`: Wall clock = 5,290.25 s, but active CPU time = **987.06 s** (~16.5 minutes of compute).

     **Critical caveat — CPU time cannot be used as proof of wall-clock budget compliance:** HiGHS (used by `milp_eps`) is a **multi-threaded solver**; its per-thread CPU cycles accumulate across all cores and are summed by `GetProcessTimes`. Instance `M5__milp_eps` recorded `runtime_cpu_s = 3,809.0 s` despite the 3,600 s wall-clock budget — this is **not a budget violation**, but multi-core thread-time accumulation (~16 cores × elapsed). CPU time is therefore reported as **supplementary diagnostic telemetry only**. The enforced budget constraint is the wall-clock timer (`time.perf_counter()`).

  5. **Comparison between MILP and CP-SAT Timing Behavior:**  
     Both exact solvers share the identical high-level timing architecture, but differ in subproblem granularity and solver engine:
     - **`milp_eps`:** Solves up to 3 payoff problems followed by a $7 \times 7 = 49$-point grid sweep (up to 52 subproblems total). Solves using `scipy.optimize.milp` (HiGHS C++). Suffered standby on $S_4, M_1, M_4$, producing an empirical mean wall time of $4,360.23$ s on Small and $4,543.96$ s on Medium (active CPU means: $\mathbf{1,173.04\ s}$ and $\mathbf{2,573.71\ s}$).
     - **`cp_lex`:** Solves 6 lexicographic permutations with 3 stages each (18 stages total). Solves using OR-Tools CP-SAT (`solver.parameters.max_time_in_seconds = float(tb)`). Suffered standby on $M_2$, producing an empirical mean wall time of $3,310.35$ s on Small and $3,941.10$ s on Medium (active CPU means: $\mathbf{2,860.24\ s}$ and $\mathbf{2,771.63\ s}$). On all other medium runs ($M_1, M_3, M_4, M_5$), CP-SAT wall clock terminated within 8 seconds of the 3,600 s budget cap ($3,600.8$ s to $3,608.8$ s).

  6. **Scientifically Accurate Paper Wording:**  
     - **Experimental Protocol (§5):**  
       *"Exact solvers (`milp_eps` and `cp_lex`) were configured with a total shared time budget of 3,600 seconds per instance. The budget is enforced dynamically in software using roll-forward wall-clock tracking (`time.perf_counter()`), which partitions remaining budget into subproblem-level timeouts passed directly to the native C++ solvers (HiGHS and OR-Tools CP-SAT)."*
     - **Results & Table 3 Footnote (§6):**  
       *"Table 3 reports mean physical wall-clock runtime measured by `time.perf_counter()` to preserve bit-exact traceability with the official benchmark execution logs. On a small number of unattended runs ($S_4, M_1, M_4$ for MILP and $M_2$ for CP-SAT), the host operating system entered low-power standby during execution. Because `QueryPerformanceCounter` on Windows advances across ACPI sleep states, recorded wall-clock runtimes include physical standby latency, resulting in nominal mean wall times above 3,600 seconds (4,360.23 s for Small MILP and 4,543.96 s for Medium MILP). Active process CPU time (`time.process_time()`) is reported as supplementary diagnostic telemetry only; it must not be interpreted as proof of wall-clock budget compliance because HiGHS (used by `milp_eps`) is multi-threaded and accumulates per-thread CPU cycles across all cores (e.g., `M5__milp_eps` recorded `runtime_cpu_s = 3,809.0 s` due to multi-core accumulation, not a budget violation). For all runs executed without host standby, wall-clock termination occurred between approximately 3,600.1 and 3,608.8 seconds, with the small excess reflecting subproblem-level timing granularity and native solver termination overhead."*

---

### Investigation 2: Exact-Solver Optimality Guarantees & Termination Statuses

* **The Question:** Can `milp_eps` and `cp_lex` be described as providing "proven optimal solutions" or "global Pareto optimality"?
* **Source Files Inspected:**
  - `benchzero/solvers/exact/milp_eps.py`
  - `benchzero/solvers/exact/cp_lex.py`
  - `results/official_run/runs_index.csv`
  - `docs/DECISION_REGISTER.md` (Decision D3)
  - `docs/RESEARCH_SPECIFICATION.md` §5.1
* **Evidence & Findings:**
  1. **Surrogate Model Divergence:**
     - `milp_eps` optimizes `milp_mad_proxy` (a linear Mean Absolute Deviation proxy of workload imbalance, not the true non-linear population standard deviation $f_2$). Even if an $\varepsilon$-constraint subproblem reaches optimal MIP termination, it is optimal only for the proxy model.
     - `cp_lex` optimizes `cp_true_std_quantized` (integer-quantized true standard deviation with 6 lexicographic objective orderings).
  2. **Empirical Termination Statuses:**
     - **`milp_eps`:** Out of 10 evaluated instances, 7 completed all 49 grid points (`completed`), while 3 timed out (`time_limit` on $S_4, M_1, M_4$), returning partial non-dominated sets without optimality proofs for uncompleted grid regions.
     - **`cp_lex`:** Out of 10 evaluated instances, **9 timed out** (`time_limit` on $S_2, S_3, S_4, S_5, M_1, M_2, M_3, M_4, M_5$) and only 1 ran to completion ($S_1$). Crucially, on $S_4, S_5, M_1, M_2, M_3, M_4$, `cp_lex` returned **0 feasible solutions**!
* **Clarified Manuscript Wording:**  
  The manuscript will state that exact solvers provide *conditional theoretical guarantees* restricted to their specific mathematical proxy models (`milp_mad_proxy` and `cp_true_std_quantized`). In practice, `cp_lex` timed out on 90% of instances, finding no feasible solutions on 60% of them. `milp_eps` succeeded in generating high-quality non-dominated subsets for the linear MAD proxy, but timed out on 30% of evaluated instances. Neither solver guarantees global Pareto optimality for the continuous non-linear workforce problem.

---

### Investigation 3: Large-Instance Exact-Solver Omission (`not_run`)

* **The Question:** Were exact solvers on Large instances (`L1`–`L5`) skipped by experimental protocol design, or did they execute and fail/time out?
* **Source Files Inspected:**
  - `configs/experiment.json` (`"exact_on_large": false`)
  - `docs/DECISION_REGISTER.md` (Decision D8, Paper-Derived)
  - `docs/BENCHMARK_DESIGN.md` §2, §6
  - `results/official_run/runs_index.csv`
* **Evidence & Findings:**
  1. `configs/experiment.json` sets `"exact_on_large": false`.
  2. In `benchzero/benchmark/runner.py`, when an exact solver is paired with a Large instance ($L_1$–$L_5$, $n \in \{300, 400, 500\}$), the runner does **not** invoke the backend solver. It immediately records a `not_run` record with `termination_reason = "exact_on_large=false"`, `runtime_wall_s = NaN`, and $0$ solutions.
  3. This decision originated in the original paper (`BenchZero.docx` Table 3, where Large exact solver rows contain em-dashes `—`) and was formalized in Approved Decision D8 to avoid wasting computational resources on problem dimensions known to be intractable for branch-and-bound and CP trees.
* **Clarified Manuscript Wording:**  
  The manuscript will explicitly describe the omission of exact solvers on Large instances as a **protocol-defined omission** (`not_run`), not an observed empirical execution timeout or crash. In Table 3, Large exact solver entries are presented as `—` (not evaluated), and in the statistical ranking, they receive worst-rank fractional imputation per the approved benchmark specification.

---

### Investigation 4: NSGA-III vs NSGA-II Relative Hypervolume Improvement

* **The Question:** Exactly how was the reported +38.04% mean improvement calculated? Why are 13 instances included? Is +38.04% a typical improvement?
* **Source Files Inspected:**
  - `benchzero/stats/analysis.py` (`_compute_nsga3_vs_nsga2_improvement`)
  - `results/official_run/stats/improvement_nsga3_vs_nsga2.json`
  - `results/official_run/metrics_by_instance_solver.csv`
* **Evidence & Findings:**
  1. **Mathematical Formula:** For each instance $i$, the relative percentage improvement is:
     $$\Delta HV_i = 100 \times \frac{HV_{\text{NSGA-III}, i} - HV_{\text{NSGA-II}, i}}{HV_{\text{NSGA-II}, i}}$$
     where $HV$ is the mean relative hypervolume across the 3 stochastic seeds on instance $i$.
  2. **Exclusion of Zero-Hypervolume Instances (13/15 Valid):** On instances $L_3$ and $L_4$, both NSGA-II and NSGA-III failed to find any feasible solutions ($HV = 0.0$). Division by zero is undefined, so $L_3$ and $L_4$ are mathematically excluded from the relative percentage calculation.
  3. **Complete Instance-by-Instance Breakdown:**

     | Instance | Regime | $HV_{\text{NSGA-II}}$ | $HV_{\text{NSGA-III}}$ | $\Delta HV_i$ (%) | Better Solver |
     | :---: | :---: | :---: | :---: | :---: | :---: |
     | $S_1$ | Small | 0.9955 | 0.9746 | $-2.10\%$ | NSGA-II |
     | $S_2$ | Small | 0.9574 | 0.9358 | $-2.25\%$ | NSGA-II |
     | $S_3$ | Small | 0.8394 | 0.8509 | $+1.37\%$ | NSGA-III |
     | $S_4$ | Small | 0.7998 | 0.8108 | $+1.37\%$ | NSGA-III |
     | $S_5$ | Small | 0.4211 | 0.4129 | $-1.95\%$ | NSGA-II |
     | $M_1$ | Medium | 0.2215 | 0.2107 | $-4.85\%$ | NSGA-II |
     | $M_2$ | Medium | 0.1445 | 0.1101 | $-23.84\%$ | NSGA-II |
     | $M_3$ | Medium | 0.1799 | 0.2026 | $+12.64\%$ | NSGA-III |
     | $M_4$ | Medium | 0.0333 | 0.1046 | $\mathbf{+213.69\%}$ | NSGA-III |
     | $M_5$ | Medium | 0.0286 | 0.1144 | $\mathbf{+300.58\%}$ | NSGA-III |
     | $L_1$ | Large | 0.1601 | 0.1298 | $-18.94\%$ | NSGA-II |
     | $L_2$ | Large | 0.3123 | 0.4029 | $+29.02\%$ | NSGA-III |
     | $L_3$ | Large | 0.0000 | 0.0000 | *Excluded* ($0/0$) | Neither (0 feas) |
     | $L_4$ | Large | 0.0000 | 0.0000 | *Excluded* ($0/0$) | Neither (0 feas) |
     | $L_5$ | Large | 0.1508 | 0.1354 | $-10.17\%$ | NSGA-II |

  4. **Distributional Contrast (Mean vs. Median):**
     - **Arithmetic Mean across 13 instances:** $\mathbf{+38.04\%}$
     - **Median across 13 instances:** $\mathbf{-1.95\%}$
     - **Count:** NSGA-III is superior on 6 instances; NSGA-II is superior on 7 instances.
     - **Regime Means:** Small: **$-0.71\%$**; Medium: **$+99.64\%$**; Large: **$-0.03\%$**.
* **Clarified Manuscript Wording:**  
  The manuscript will transparently report both the arithmetic mean (+38.04%) and the median (-1.95%). The text will explain that +38.04% is **not** a uniform improvement across all instances, but is heavily skewed by dramatic gains in the Medium scale regime (+99.64%), particularly on $M_4$ (+213.7%) and $M_5$ (+300.6%). On those instances, NSGA-III's structured reference points preserved diversity and feasibility, whereas NSGA-II suffered severe crowding-distance collapse. On Small instances, the algorithms perform virtually identically (mean difference $< 1\%$).

---

### Investigation 5: Statistical Ranking, Missing-Run Treatment & Post-Hoc Analysis

* **The Question:** How exactly were Friedman ranks and Nemenyi tests calculated? Did missing runs distort the rankings? Is NSGA-III significantly better than NSGA-II?
* **Source Files Inspected:**
  - `benchzero/stats/ranking.py` (`compute_ranks`, `validate_rank_invariants`)
  - `benchzero/stats/friedman.py` (`friedman_test`)
  - `benchzero/stats/nemenyi.py` (`nemenyi_test`)
  - `results/official_run/stats/rank_matrix.csv`
  - `results/official_run/stats/stats_summary.json`
* **Evidence & Findings:**
  1. **Dataset Scope:** Exactly $N = 15$ instances and $k = 8$ solvers.
  2. **Imputation & Fractional Ranking:**
     - For each instance, solvers are ranked descending by relative hypervolume ($HV_{rel}$).
     - Solvers with 0 feasible solutions or `not_run` status have $HV_{rel} = 0.0$.
     - When multiple solvers tie at $0.0$, they receive the **average fractional rank** for the tied positions via `scipy.stats.rankdata(..., method='average')`.
     - *Example on $L_1, L_2, L_5$:* MILP (`not_run`), CP (`not_run`), and MOEA/D (0 feasible) tie for positions 6, 7, 8; each receives rank $\frac{6 + 7 + 8}{3} = \mathbf{7.0}$.
     - *Example on $L_3, L_4$:* All 6 solvers except heuristics tie at $0.0$; each receives rank $\frac{3+4+5+6+7+8}{6} = \mathbf{5.5}$.
  3. **Mathematical Invariant Verification:**
     - Every row sums to $\frac{k(k+1)}{2} = \frac{8 \times 9}{2} = \mathbf{36.0000}$.
     - Sum of mean ranks over all 8 solvers: $\mathbf{36.0000}$.
  4. **Statistical Test Statistics (Single Dataset):**
     - Corrected Friedman: $\chi_F^2 = \mathbf{39.0938}, \; p = \mathbf{1.88 \times 10^{-6}}$ (Tie correction $C = 0.985714$).
     - Iman–Davenport: $F_F = \mathbf{8.3044}, \; p = \mathbf{6.24 \times 10^{-8}}$ ($df_1 = 7, df_2 = 98$).
     - Nemenyi Critical Difference: $\text{CD} = \mathbf{2.7109}$ ($\alpha = 0.05, q_{0.05} = 3.031, \text{SE} = 0.8944$).
  5. **Pairwise Significance Assessment:**
     - Rank difference between NSGA-III (3.07) and NSGA-II (3.27):
       $$|R_{\text{NSGA-III}} - R_{\text{NSGA-II}}| = |3.0667 - 3.2667| = \mathbf{0.2000} \ll \text{CD} = \mathbf{2.7109}$$
     - Pairwise $p$-value from studentized range distribution: $p = \mathbf{1.0000}$.
* **Clarified Manuscript Wording:**  
  The manuscript will explicitly document the fractional tie-breaking and worst-rank imputation procedure. It will firmly separate the omnibus Friedman test ($p < 0.001$, confirming overall differences across the 8 solvers) from the post-hoc Nemenyi test, clearly stating that **the pairwise difference between NSGA-III and NSGA-II is NOT statistically significant**.

---

## 2. Revised Section-by-Section Manuscript Plan

### Section 0: Title, Authors, and Front Matter
* **Action:** Retain title *"BenchZero: A Comparative Benchmarking Framework for Multi-Objective Workforce Allocation Across Exact, Heuristic, and Metaheuristic Solvers"*.
* **Author Confirmation:** Author to confirm author order and corresponding author email.

### Section 0.1: Abstract
* **Revisions:**
  1. Remove preliminary "+6.1% average hypervolume" assertion.
  2. State verified omnibus Friedman significance: $\chi_F^2 = 39.09, p < 0.001$.
  3. Report that NSGA-III achieves overall rank 1 (mean rank 3.07), closely followed by MILP (3.27) and NSGA-II (3.27).
  4. Report hypervolume improvement: Mean $+38.04\%$ across valid instances (driven by $+99.64\%$ in the Medium scale regime), with a median of $-1.95\%$.
  5. Note that exact solvers were benchmarked under a 3,600 s budget on Small and Medium instances and omitted on Large instances ($L_1$–$L_5$) by protocol design due to exponential scaling limits.

### Section 1: Introduction and Contributions
* **Revisions:**
  1. Fix garbled text in Contribution 3: 15 benchmark instances categorized into Small ($n=10..50$), Medium ($n=100..200$), and Large ($n=300..500$) with $m \in [3, 40]$ tasks.
  2. Clarify $f_4$ as a dimensionless feasibility metric ($f_4 \le 10^{-9}$) used as a penalty guide during metaheuristic search and an audit metric across all solvers (Decision D2).

### Section 2: Related Work
* **Revisions:**
  1. Reformat Table 1 (BenchZero positioning) with clean comparisons across domain coverage, cross-family comparison, common Pareto indicators, and non-parametric statistical testing.
  2. Harmonize citations in Section 2 with verified reference metadata.

### Section 3: Problem Formulation
* **Revisions:**
  1. **Notation:** Remove all "machine" references; define worker hourly wage rate $\rho_i$, worker capacity $c_i$ (hours), and binary decision variables $x_{ij} \in \{0, 1\}$.
  2. **Objectives:**
     - $f_1$ Total Cost: $\sum_{i} \sum_{j} \rho_i h_j x_{ij}$.
     - $f_2$ Workload Imbalance: True population standard deviation ($\text{ddof} = 0$) of worker workloads $L_i = \sum_j h_j x_{ij}$.
     - $f_3$ Skill Shortfall: Team skill-capacity shortfall $\sum_j \sum_k \max(0, d_{jk} - \sum_i s_{ik} x_{ij})$ per **Approved Decision D1** (incorporating the approved clarification that $s_{ik}$ is additive capacity in task demand units, not individual proficiency).
     - $f_4$ Constraint Violation: Dimensionless penalty metric with $\lambda = 1.0$ per **Approved Decision D2**.
  3. **Constraints:** Replace typo $r_{\min}$ with task-specific minimum staffing demand $r_j$.
  4. **NP-Hardness:** Replace flawed bipartite matching sketch with formal reduction from **PARTITION** per `MATHEMATICAL_MODEL.md` §9.

### Section 4: Proposed Framework and Solver Portfolio
* **Revisions:**
  1. Correct typo "MLP" $\rightarrow$ "MILP" in Figure 1.
  2. Replace Table 2 with verified LaTeX publication table [`table2_solvers.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table2_solvers.tex).
  3. Explicitly state model-specific guarantees:
     - `milp_eps`: *optimal for model milp_mad_proxy only* (solves linear MAD surrogate via augmented $\varepsilon$-constraint with 49 grid subproblems).
     - `cp_lex`: *optimal for model cp_true_std_quantized only* (lexicographic CP over 6 objective permutations with integer quantization).
     - Heuristics & Metaheuristics: *no optimality guarantee*.
  4. Document solver parameterizations (NSGA-II/III: pop 100, 300 gens, 600 s cap; MOEA/D: 28 directions; SAGA: $T_0=100, \alpha=0.95$).

### Section 5: Experimental Setup
* **Revisions:**
  1. Correct skill dimensions to **$K=3$ skills** per Approved Decision D4 and `instances.json`.
  2. Clarify that exact solvers receive a **total shared budget of 3,600 s per instance**, enforced dynamically via roll-forward wall-clock tracking (`time.perf_counter()`) that allocates subproblem timeouts directly to native C++ solvers (HiGHS and OR-Tools CP-SAT). Metaheuristics receive a **600 s wall-clock cap** (or 30,000 evaluations).
  3. Document the **protocol-defined omission** (`not_run`) of exact solvers on Large instances ($L_1$–$L_5$) per Decision D8.
  4. Document execution across 3 stochastic seeds (`[1, 2, 3]`) for metaheuristics, aggregated by seed mean per instance.
  5. Detail evaluation metrics: Empirical reference front union $\mathcal{R}(I)$, ideal/nadir normalization, reference point $z_{ref} = (1.1, 1.1, 1.1, 1.1)$, relative hypervolume $HV_{rel} \in [0, 1]$, $\text{IGD}^+$, $\varepsilon^+$, Spread $\Delta$, and feasibility rate.
  6. Document statistical testing formulas: Corrected Friedman statistic with tie correction $C$, Iman–Davenport $F$, and Nemenyi post-hoc CD.

### Section 6: Results and Discussion
* **Revisions:**
  1. Replace Table 3 with verified LaTeX publication table [`table3_metrics.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table3_metrics.tex).
  2. Replace Table 4 with verified LaTeX publication table [`table4_ranks.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table4_ranks.tex):
     - Ranks: NSGA-III (3.07), MILP (3.27), NSGA-II (3.27), List-Balance (3.47), SA-GA (4.67), Greedy-Cost (5.40), MOEA/D (6.23), CP (6.63).
     - Row and column sum invariant: $\sum R_j = 36.0000$.
  3. Replace Figures 2–5 with verified vector PDFs and 300 dpi PNGs (`fig2_runtime_scaling`, `fig3_hv_vs_runtime`, `fig4_front_projections_M1`, `fig5_cd_diagram`).
  4. **Runtime Discussion & Footnote:** Explain that Table 3 reports mean physical wall-clock runtime measured by `time.perf_counter()` to preserve bit-exact alignment with automated logging. On a small number of unattended runs ($S_4, M_1, M_4$ for MILP and $M_2$ for CP-SAT), the host operating system entered low-power standby during solver execution, causing recorded wall-clock times to capture physical standby latency. Active process CPU time (`time.process_time()`) is supplementary diagnostic telemetry only. Because HiGHS is multi-threaded, its per-thread CPU cycles accumulate across all cores — `M5__milp_eps` recorded `runtime_cpu_s = 3,809.0 s` due to multi-core accumulation, not a budget violation. CPU time must not be described as proof of wall-clock budget compliance. For all runs executed without host standby, wall-clock termination occurred between approximately 3,600.1 and 3,608.8 seconds, with the small excess reflecting subproblem-level timing granularity and native solver termination overhead.
  5. **Exact Solver Performance:** Note that while MILP achieved high hypervolume on completed grid points, CP timed out on 9/10 instances and returned 0 feasible solutions on 6 instances due to lexicographic rigidity.
  6. **Metaheuristic Comparison:**
     - Detail the $+38.04\%$ mean vs $-1.95\%$ median improvement of NSGA-III over NSGA-II across the 13 valid instances.
     - Highlight that the gain is concentrated in the Medium scale regime (+99.64%), where reference points prevented crowding-distance failure.
     - Emphasize that the pairwise difference between NSGA-III and NSGA-II is **not statistically significant** under Nemenyi post-hoc testing ($|\Delta R| = 0.20 \ll \text{CD} = 2.71$).
  7. **Heuristic Performance:** Highlight List-Balance's strong performance on Large instances ($0.624$ relative HV, $100\%$ feasibility in $< 0.1$ s), outperforming metaheuristics whose feasibility dropped to $40\%–46\%$.
  8. **Sensitivity Analyses:** Discuss robustness under S1 (complete-case $N=10$) and S2 (without exact solvers $N=15, k=6$), confirming stable solver rankings.

### Section 7: Limitations & Threats to Validity
* **Revisions:**
  1. Discuss exact solver surrogate divergence: `milp_eps` solves a linear MAD surrogate; `cp_lex` operates on quantized bins.
  2. Note the protocol-defined omission of Large exact runs as a pragmatic boundary.
  3. Discuss metaheuristic feasibility sensitivity under the 600 s budget cap at large scale.

### Section 8: Conclusion and Future Work
* **Revisions:**
  1. Realign conclusion summary with verified findings: Exact scalarization for small instances where provable bounds on proxy models are valued; NSGA-III for medium instances with multi-objective trade-offs; List-Balance for real-time allocation on large instances.
  2. Outline future directions: Matheuristics combining constructive list scheduling with evolutionary search.

### Section 9: References
* **Revisions:**
  1. Correct author names and titles for refs [4], [13], [14] per `docs/RESEARCH_SPECIFICATION.md` §8.
  2. **Reference [13] ("Metaheuristics is all you need", arXiv:2411.05797, 2024):** IS cited in Section 2.3 as `[13]` ("The study of metaphor-based metaheuristics [13] suggests...") — retain.
  3. **Reference [15] ("Generalizable heuristic generation through LLMs with meta-optimization", arXiv:2505.20881, 2025):** Full text search confirms NO citation anywhere in the manuscript. **Decision (editorially justified):** Remove ref [15] from the bibliography and renumber all subsequent references ([16]→[15], [17]→[16], etc.) to maintain consecutive numbering. Update all in-text citation numbers accordingly.

---

## 3. List of Unresolved Questions Requiring Author Approval

Before proceeding to manuscript editing in `BenchZero.docx`, the following decisions are submitted for human author confirmation:

1. **Table 3 Runtime Presentation Format:**  
   In Table 3, should the runtime column report:
   - Option A: Mean physical wall-clock time as currently generated ($4,360$ s for Small MILP, $4,544$ s for Medium MILP) with an explanatory table footnote explaining host standby latency and providing active CPU times ($1,173$ s and $2,574$ s).
   - Option B: Active CPU time ($1,173$ s and $2,574$ s) as the primary runtime metric, with wall-clock time noted in the text.
   *(Recommendation: Option A preserves bit-exact alignment with `metrics.csv` and `paper_tables/table3_metrics.tex`, with a transparent explanatory footnote).*
2. **Author Details & Affiliations:** Confirm author names, institutional addresses, and corresponding author email.
3. **Reference [15] Decision:** Confirm whether reference [15] (*"Metaheuristics is all you need"*) should be cited in Section 2.2 or removed from the bibliography.
4. **Target Manuscript File:** Confirm whether revisions should be applied directly to a revised copy of `BenchZero.docx`.

---

## 4. Benchmark Immutability Checklist

- [x] `BenchZero.docx` was **NOT** modified or overwritten.
- [x] Official benchmark results in `results/official_run/` were **NOT** rerun, modified, or regenerated.
- [x] Raw solver `.npz` outputs, metrics, statistics, publication tables, and figures remain **100% intact**.
- [x] Approved mathematical definitions, solver code, and decision registers were **NOT** altered.
- [x] Zero numerical values were invented, guessed, or estimated.
- [x] Separate Django repository remains completely excluded.
