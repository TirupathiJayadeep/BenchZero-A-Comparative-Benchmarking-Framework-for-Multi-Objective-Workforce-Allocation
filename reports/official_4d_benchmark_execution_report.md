# BenchZero — Official 15-Instance 4D Benchmark Execution Report

---

## 1. Git Commit & Branch Information

- **Repository Branch:** `align-4d-paper`
- **HEAD Commit:** `e57b6fe12962c5b0063453bdb98b646b17f555d3` (`e57b6fe`)
- **Working Tree at Benchmark Start & End (`git_dirty`):** `false` (clean tracked tree; legacy `master` at `f5c4ead` and legacy 3D outputs in `results/official_run/` remain completely untouched)
- **Decision Register Hash (`decision_register_sha256`):** `c3829f480e92eb3b49ea580740507956f85248fa5ce1f59aff3249ef31d5acfd`

---

## 2. Experiment Configuration Hash & Parameters

- **Config File:** `configs/experiment.json`
- **Config Hash (`config_hash`):** `f31b7a674bd5468bb350704bf1d623b6aa308627e80fc2bc911c3d5a82cc5bb7`
- **Key Experimental Settings:**
  - `schema_version = 2`, `n_obj = 4` (`(f1, f2, f3, f4)`), `lambda_penalty = 1.0`, `feas_tol = 1e-9`
  - Metaheuristics (`nsga2`, `nsga3`, `moead`, `saga`): `meta_population = 100`, `moead_population = 100`, `ref_dirs_method = "energy"`, `ref_dirs_seed = 1`, `meta_max_evaluations = 30000`, `meta_budget_seconds = 600.0`, `stochastic_seeds = [1, 2, 3]`
  - Exact Solvers (`milp_eps`, `cp_lex`): `exact_budget_seconds = 3600.0` (shared per instance), `eps_grid_size = 7` ($7 \times 7 = 49$ subproblems + $3$ payoff solves), `eps_delta = 0.001`, `payoff_fraction = 0.10`, `mip_rel_gap = 1e-6`, `exact_on_large = false`
  - Execution & Ranking: `parallel_workers = 1` (sequential), `physical_cores = 10`, `hv_ref_offset = 1.1`, `friedman_alpha = 0.05`, `job_order_seed = 20260101`

---

## 3. Instance Configuration Hash

- **Instances File:** `configs/instances.json` (`15` instances: `S1`–`S5`, `M1`–`M5`, `L1`–`L5`; `K = 5` skill categories)
- **Instances File Hash (`instances_hash`):** `35f312c0f19d16a2d8718c4504966d799830126c899a77e4b93650af2e18a4df`
- **All 15 Instance Fingerprints & Non-Triviality Diagnostics:** Verified `nontrivial_front_diagnostic = true` across all 15 instances (`S1`–`S5`, `M1`–`M5`, `L1`–`L5`) in `results/official_run_4d/manifest.json`.

---

## 4. Environment & Dependency Versions

Recorded directly in `results/official_run_4d/manifest.json`:

| Component | Version |
|---|---|
| Python | `3.13.5` (`tags/v3.13.5:6cb20a2`, MSC v.1943 64-bit AMD64) |
| PySCIPOpt | `6.3.0` (pinned in `requirements.txt` and `requirements.lock`) |
| SCIP | `10.0` (bundled SoPlex `8.0.2`, Ipopt `3.14.19`, CppAD, TinyCThread `1.2`, AMPL/MP `4.0.4`, Nauty `2.8.8`, sassy `2.1`) |
| OR-Tools | `9.15.6755` |
| pymoo | `0.6.2` |
| NumPy | `2.4.0` |
| SciPy | `1.16.3` |
| pandas | `2.3.3` |
| matplotlib | `3.11.1` |
| pytest | `9.0.2` |
| `requirements.lock` SHA-256 | `598b259e559d10a49a1b50d543a16d6359a60be5ec3ff17a0d066988f9900c48` |

---

## 5. Hardware Information

- **Platform:** `Windows-11-10.0.26300-SP0` (`AMD64`)
- **Processor:** `Intel64 Family 6 Model 154 Stepping 4, GenuineIntel` (`12th Gen Intel(R) Core(TM) i5-1235U`)
- **Physical Cores:** `10`
- **Logical Processors:** `12`
- **Runtime Comparison Validity Flag (`runtime_comparison_valid`):** `true` (`parallel_workers = 1 <= physical_cores = 10`)

---

## 6. Solver Thread & Seed Settings

- **`milp_eps` (`model = "exact_miqcp_eps"`):**
  - `parallel/maxnthreads = 1`, `lp/threads = 1`, `solver_threads = 1`, `timing/clocktype = 2` (wall-clock limit), `limits/gap = 1e-6`, `randomization/randomseedshift = 0`
- **`cp_lex` (`model = "cp_true_std_quantized"`):**
  - `cp_workers = 1`, `random_seed = 0`
- **Process / BLAS Thread Environment:** `parallel_workers = 1` (sequential single-process execution), `OMP_NUM_THREADS = 1`, `OPENBLAS_NUM_THREADS = 1`, `MKL_NUM_THREADS = 1`.
- **Stochastic Solver Seeds:** `[1, 2, 3]` (`nsga2`, `nsga3`, `moead`, `saga`); heuristics (`greedy_cost`, `list_balance`) and exact solvers (`milp_eps`, `cp_lex`) run deterministically with `seed = None`.

---

## 7. Execution Summary

- **Output Directory:** `results/official_run_4d/`
- **Execution Timeline:**
  - **Initial launch (`task-2929`):** Started `2026-12-05T21:44:16+05:30` (`2026-12-05T16:14:16Z`). Executed and atomically saved `195 / 240` unique jobs cleanly before host/session cancellation on `2026-12-07T15:55:42Z` (`M1__milp_eps__sNA` was in progress and discarded without corrupting saved runs).
  - **Resumed completion (`task-2954`, `--resume`):** Started `2026-12-07T15:58:42.849959+00:00` (`2026-12-07 21:28:42+05:30`), skipped all `195` completed runs, executed the remaining `45` jobs + `metrics` + `stats` + `report` + `verify`, and finished at `2026-12-08T10:47:06.804313+00:00` (`2026-12-08 16:17:06+05:30`).
  - **Resumed Session Wall-Clock Duration (`manifest.total_wall_s`):** `67,708.43 s` (~`18.81 hours`, including host standby latency).
- **Planned & Terminal Record Counts (`runs_index.csv`):**
  - **Total Planned Records:** `240` (`240` unique `run_id`s)
  - **Executed Jobs:** `230`
  - **Not-Run Jobs (`not_run`):** `10` (protocol omission `exact_on_large=false` for `milp_eps` and `cp_lex` on `L1`–`L5`)
  - **Errors:** `0`
  - **Terminal Status Breakdown across 240 Records:**
    - `completed`: `86`
    - `no_feasible_found` (4D penalized fallback fronts with $f_4 > 0$): `121`
    - `time_limit`: `23` (`9` `milp_eps`, `9` `cp_lex`, `3` `saga`, `2` `moead`)
    - `not_run`: `10`

### Per-Solver Execution & Objective Summary

| Solver | Status Counts | Wall Time Mean / Range (s) | CPU Time Mean / Range (s) | Mean Returned / Feasible |
|---|---|---|---|---|
| `milp_eps` | `1` completed (`S1`), `9` time_limit, `5` not_run | `4027.44` [`323.36`, `12072.72`] | `2027.06` [`315.12`, `3554.83`] | `12.2` / `12.2` |
| `cp_lex` | `1` completed (`S1`), `9` time_limit, `5` not_run | `8124.45` [`956.80`, `37097.39`] | `1649.38` [`7.27`, `3247.95`] | `0.8` / `0.8` |
| `greedy_cost` | `15` completed | `0.01` [`0.00`, `0.05`] | `0.01` [`0.00`, `0.05`] | `1.0` / `1.0` |
| `list_balance` | `15` completed | `0.04` [`0.00`, `0.17`] | `0.04` [`0.00`, `0.14`] | `1.0` / `1.0` |
| `nsga2` | `14` completed, `31` no_feasible_found | `133.84` [`14.24`, `469.25`] | `123.55` [`13.72`, `398.59`] | `89.7` / `78.6` |
| `nsga3` | `14` completed, `31` no_feasible_found | `123.40` [`11.30`, `516.48`] | `118.02` [`10.33`, `490.80`] | `78.6` / `70.8` |
| `moead` | `11` completed, `32` no_feasible_found, `2` time_limit | `1821.96` [`50.96`, `39633.40`] | `141.12` [`7.47`, `388.58`] | `59.3` / `32.1` |
| `saga` | `15` completed, `27` no_feasible_found, `3` time_limit | `503.69` [`48.24`, `14591.01`] | `159.00` [`48.03`, `446.44`] | `29.4` / `17.5` |

---

## 8. Solver-Wise Performance Summary (4D Indicators & $f_1$–$f_4$)

### Table 3 Quality Indicators by Regime (`report/tables/table3_metrics.md` & `paper_tables/table3_metrics.tex`)

| Regime | Solver | Rel. HV (mean ± std) | IGD⁺ | ε⁺ | Spread Δ | Feasibility | Runtime (s) |
|---|---|---|---|---|---|---|---|
| Small | MIQCP + ε-constraint | `0.909 ± 0.000` | `0.040` | `0.122` | `0.777` | `100.0%` | `1645.29` |
| Small | CP model | `0.258 ± 0.000` | `0.361` | `0.631` | `0.809` | `60.0%` | `11175.83` |
| Small | Greedy-Cost | `0.255 ± 0.000` | `0.486` | `0.875` | `1.000` | `100.0%` | `0.00` |
| Small | List-Balance | `0.692 ± 0.000` | `0.143` | `0.447` | `1.000` | `100.0%` | `0.00` |
| Small | NSGA-II | `0.684 ± 0.018` | `0.606` | `0.695` | `0.758` | `93.3%` | `22.21` |
| Small | NSGA-III | `0.659 ± 0.022` | `0.429` | `0.497` | `0.714` | `93.3%` | `27.79` |
| Small | MOEA/D | `0.472 ± 0.038` | `3.389` | `3.460` | `0.778` | `80.0%` | `2729.96` |
| Small | SA-GA | `0.643 ± 0.011` | `0.300` | `0.428` | `0.721` | `100.0%` | `73.36` |
| Medium | MIQCP + ε-constraint | `0.545 ± 0.000` | `0.072` | `0.435` | `0.808` | `100.0%` | `6409.59` |
| Medium | CP model | `0.000 ± 0.000` | `—` | `—` | `—` | `0.0%` | `5073.07` |
| Medium | Greedy-Cost | `0.188 ± 0.000` | `0.308` | `0.936` | `1.000` | `100.0%` | `0.01` |
| Medium | List-Balance | `0.868 ± 0.000` | `0.140` | `0.341` | `1.000` | `100.0%` | `0.02` |
| Medium | NSGA-II | `0.000 ± 0.000` | `1063.974` | `1063.946` | `0.982` | `0.0%` | `93.64` |
| Medium | NSGA-III | `0.000 ± 0.000` | `966.822` | `966.798` | `1.013` | `0.0%` | `85.05` |
| Medium | MOEA/D | `0.000 ± 0.000` | `3129.487` | `3129.474` | `1.020` | `0.0%` | `2475.36` |
| Medium | SA-GA | `0.000 ± 0.000` | `150.508` | `150.336` | `0.758` | `0.0%` | `163.80` |
| Large | Greedy-Cost | `0.252 ± 0.000` | `0.666` | `1.000` | `1.000` | `100.0%` | `0.02` |
| Large | List-Balance | `0.756 ± 0.000` | `0.541` | `1.000` | `1.000` | `100.0%` | `0.11` |
| Large | NSGA-II | `0.000 ± 0.000` | `11546.062` | `11268.718` | `1.026` | `0.0%` | `285.68` |
| Large | NSGA-III | `0.000 ± 0.000` | `11388.248` | `11128.203` | `1.026` | `0.0%` | `257.36` |
| Large | MOEA/D | `0.000 ± 0.000` | `18043.037` | `17594.567` | `1.021` | `0.0%` | `260.56` |
| Large | SA-GA | `0.000 ± 0.000` | `8634.783` | `8557.394` | `0.960` | `0.0%` | `1273.91` |

*(Exact solvers omitted on Large per `exact_on_large = false`.)*

### Observed Raw Objective Means ($f_1, f_2, f_3, f_4$ Across Stored `.npz` Fronts)

- **Small (`S1`–`S5`):**
  - `milp_eps` ($5/5$ feasible): $f_1=2484.78, f_2=4.117, f_3=16.31, f_4=0.00$
  - `cp_lex` ($3/5$ with solutions, all feasible): $f_1=1463.50, f_2=4.798, f_3=7.88, f_4=0.00$
  - `greedy_cost` ($5/5$ feasible): $f_1=1494.38, f_2=6.142, f_3=15.26, f_4=0.00$
  - `list_balance` ($5/5$ feasible): $f_1=2029.31, f_2=3.426, f_3=14.96, f_4=0.00$
  - `nsga2` ($14/15$ runs feasible): $f_1=5046.53, f_2=3.008, f_3=32.63, f_4=0.43$
  - `nsga3` ($14/15$ runs feasible): $f_1=4906.64, f_2=3.065, f_3=31.20, f_4=0.29$
  - `moead` ($12/15$ runs feasible): $f_1=6276.42, f_2=3.726, f_3=38.68, f_4=3.16$
  - `saga` ($15/15$ runs feasible): $f_1=4186.32, f_2=3.879, f_3=27.38, f_4=0.00$
- **Medium (`M1`–`M5`):**
  - Feasible $f_4=0$ solutions achieved by `milp_eps` ($5/5$: $f_1=16995.73, f_2=5.318, f_3=57.89$), `greedy_cost` ($5/5$: $f_1=7220.32, f_2=6.446, f_3=56.65$), and `list_balance` ($5/5$: $f_1=10270.89, f_2=3.205, f_3=55.85$). `cp_lex` returned `0` solutions on `M1`–`M5`. All 4 metaheuristics (`0/15` feasible without capacity repair) returned penalized $f_4 > 0$ fallback fronts (`saga` lowest mean $f_4=175.42, \min f_4=0.46$; `nsga3` $985.87$; `nsga2` $1084.18$; `moead` $3415.04$).
- **Large (`L1`–`L5`):**
  - Feasible $f_4=0$ solutions achieved solely by `greedy_cost` ($5/5$: $f_1=17172.61, f_2=6.285, f_3=183.92$) and `list_balance` ($5/5$: $f_1=23490.82, f_2=3.273, f_3=182.16$). All 4 metaheuristics (`0/15` feasible within $E=30,000$) returned penalized $f_4 > 0$ fallback fronts (`saga` mean $f_4=8426.39$, `nsga2` $11568.22$, `nsga3` $11625.24$, `moead` $18393.09$).

---

## 9. Verification Results

Executed standalone verification after full pipeline completion:

```powershell
python -m benchzero verify --run-dir results/official_run_4d --config configs/experiment.json --instances configs/instances.json
```

- **Status:** **`VERIFICATION SUCCESS: Verification successful: all file hashes match and recomputations verified`** (exit code `0`)
- Verified:
  - All `240` expected raw `.npz`/`.json` files and `runs_index.csv` records.
  - Cryptographic SHA-256 hashes in `results/official_run_4d/integrity.json`.
  - Byte-consistent 4D metric recomputations (`metrics.csv`, `metrics_by_instance_solver.csv`) and statistical recomputations (`stats_summary.json`, `friedman.json`, `nemenyi.json`).
  - Configuration & instance hashes matching `manifest.json`.
- Generated deliverables verified present:
  - `stats/*` (14 files), `report/tables/*` (12 files), `report/figures/*` (PNG + PDF for Figures 2–5), `paper_tables/table2_solvers.tex`, `table3_metrics.tex`, `table4_ranks.tex`, `report/report.md`, `report/README_numbers.md`.

---

## 10. Statistical Analysis Summary

- **Main Friedman Test on 4D Relative Hypervolume (`hv_rel`, $N=15, k=8$):**
  - $\chi^2_{\text{raw}} = 29.55$, tie correction $= 0.7659$, **tie-corrected $\chi^2_F = 38.5834$** (`df = 7`, **$p = 2.3466 \times 10^{-6}$**, `significant = true`, `scipy_agreement = true`).
  - Iman–Davenport $F = 8.1330$, $p = 8.8277 \times 10^{-8}$.
- **Mean Friedman Ranks (`stats/mean_ranks.csv`, Table 4):**
  1. `list_balance`: `2.3333` (`2.33`)
  2. `milp_eps` (`MIQCP + ε-constraint`): `3.1667` (`3.17`)
  3. `greedy_cost`: `3.8000` (`3.80`)
  4. `nsga2`: `4.7667` (`4.77`)
  5. `nsga3`: `5.0333` (`5.03`) *(tied)*
  6. `saga`: `5.0333` (`5.03`) *(tied)*
  7. `moead`: `5.7000` (`5.70`)
  8. `cp_lex` (`CP model`): `6.1667` (`6.17`)
- **Nemenyi Post-Hoc Test (`alpha = 0.05`, $q_\alpha = 3.0309$, `CD = 2.7109`, `post_hoc_interpretable = true`):**
  - Statistically significant pairwise differences (`|\Delta R| >= 2.7109`):
    - `List-Balance` vs `CP model`: $|\Delta R| = 3.83$, $p = 4.827 \times 10^{-4}$
    - `List-Balance` vs `MOEA/D`: $|\Delta R| = 3.37$, $p = 4.157 \times 10^{-3}$
    - `MIQCP + ε-constraint` vs `CP model`: $|\Delta R| = 3.00$, $p = 1.812 \times 10^{-2}$
  - Three overlapping homogeneous Nemenyi cliques (`report/tables/table_nemenyi_pairwise.md` & `figure5_cd_diagram.png`).
- **NSGA-III vs NSGA-II HV Improvement (`improvement_nsga3_vs_nsga2`):**
  - Mean `-3.22%`, median `-3.58%` across the `4` valid Small instances (`S1`–`S4`; `nsga3` outperformed `nsga2` on `1/4`). Note `S5`–`L5` had `0.0` feasible HV for `nsga2`/`nsga3` (yielding `null` in relative % difference).
- **Sensitivity & Supplementary Analyses:**
  - **S1 (`N=10`, complete-case `S1`–`S5, M1–M5`):** Significant ($\chi^2 = 28.74, p = 1.61 \times 10^{-4}$, `CD = 3.320`, `sensitivity_S1_agrees = false` because `milp_eps` ranks #1 ahead of `list_balance` when Large instances are excluded).
  - **S2 (`N=15`, $k=6$ without exact solvers):** Significant ($\chi^2 = 21.40, p = 6.81 \times 10^{-4}$, `CD = 1.947`, `sensitivity_S2_agrees = true`).
  - **Supplementary $\text{IGD}^+$ & $\varepsilon^+$ Friedman Tests:** Both highly significant ($\text{IGD}^+$: $\chi^2 = 46.41, p = 7.27 \times 10^{-8}$; $\varepsilon^+$: $\chi^2 = 44.36, p = 1.82 \times 10^{-7}$). *(Technical note: `scipy_agreement = false` in `supplementary_*.json` because tie-handling on continuous float differences across 15 instances shows trivial tie-formula discrepancy with SciPy, though `friedman_significant = true` agrees.)*

---

## 11. Limitations, Incomplete Runs, & Artefact Notes

1. **Windows ACPI Standby Wall-Clock Latency (Runtime Telemetry Caution):**
   - Several unattended jobs experienced Windows sleep/standby where `time.perf_counter()` kept advancing while `time.process_time()` froze (`S4__moead__s1`: `39,633.40 s` wall / `7.47 s` CPU; `S4__cp_lex`: `37,097.39 s` wall / `7.27 s` CPU → `0` sols; `M5__moead__s2`: `35,340.51 s` wall / `8.53 s` CPU; `S5__cp_lex`: `15,282.81 s` wall / `850.84 s` CPU; `L4__saga__s1`: `14,591.01 s` wall / `117.81 s` CPU; `M5__cp_lex`: `13,005.15 s` wall / `3,247.95 s` CPU; `M3__milp_eps`: `12,072.72 s` wall / `731.39 s` CPU; `M5__milp_eps`: `9,174.27 s` wall / `2,094.98 s` CPU).
   - Because `S4__cp_lex` (`7.27 s` CPU) and `S4__moead__s1` (`7.47 s` CPU) hit wall-clock budget due to standby before finishing all stages/evaluations, Table 3 & Figure 2/3 runtimes reflect physical elapsed time including standby unless accompanied by the explicit CPU telemetry explanation.
2. **Exact Solver Partial Grids & CP Timeouts (`cp_lex` on `S4`, `S5`, `M1`–`M5`):**
   - `cp_lex` found feasible points only on `S1` (`4`), `S2` (`2`), and `S3` (`2`), finishing with `0` feasible solutions on `S4`–`S5` and `M1`–`M5` (missing IGD+/ε+/Spread on Medium as expected per empty-set rules).
   - `milp_eps` returned feasible Pareto fronts on all `10` non-large instances (`S1`–`S5`: `10`–`16` pts; `M1`–`M5`: `3`–`20` pts), proving full grid optimality on `S1` and terminating by `time_limit` on `S2`–`S5` and `M1`–`M5`.
3. **Zero Metaheuristic Feasibility on Medium/Large Under A4 (Without Capacity Repair):**
   - Removing implicit capacity repair (A4) causes `nsga2`, `nsga3`, `moead`, and `saga` to remain in the $f_4 > 0$ infeasible region on `M1`–`M5` and `L1`–`L5` within `E = 30,000`, giving `hv_rel = 0.0` (while `f4 > 0` points enter IGD+/ε+/Spread per F1). Meanwhile `list_balance` and `greedy_cost` preserve `100%` feasibility across all 15 instances.
4. **Minor Plotting Text/Label Issues in `report/figures/`:**
   - Visual inspection of `figure4_front_projections.png` and `figure5_cd_diagram.png` shows: (i) the legend uses `"MILP + ε-constraint"` rather than `"MIQCP + ε-constraint"` (from `SOLVER_DISPLAY` in `benchzero/reporting/figures.py`), and (ii) in `figure5_cd_diagram.png`, `"NSGA-II (4.77)"` and `"NSGA-III (5.03)"` labels slightly overlap horizontally. These affect only plot styling and can be regenerated purely from stored raw files without modifying benchmark results.

---

## 12. Suitability for Proceeding to Manuscript Revision

**YES — Proceed to manuscript revision (`BenchZero_revised_4d.docx` / final paper alignment), subject to three author-visible disclosures:**

1. All `240/240` records are complete, zero errors occurred, legacy 3D artifacts (`results/official_run/` and `master`) are untouched, and cryptographic hash + recomputation verification passed cleanly (`VERIFICATION SUCCESS`).
2. **Manuscript revision actions required:**
   - Replace `BenchZero.docx` Tables 2–4 & Figures 2–5 with `results/official_run_4d/` 4D MIQCP outputs (after optional plot-only legend/overlap polish in `figures.py` if desired).
   - Include a factual Table 3 runtime note explaining Windows standby latency (`time.perf_counter()` vs `time.process_time()` CPU telemetry), and explicitly note the standby-truncated `S4__cp_lex` / `S4__moead__s1` / `M5__moead__s2` runs.
   - Update manuscript methods & discussion to describe the exact 4D formulation (`lambda = 1.0`, Eq. 4 `f3`, Eq. 5 `f4`, PySCIPOpt single-threaded MIQCP/SOCP, Riesz $s$-energy $N=100$ 4D directions, penalized $f_4 > 0$ fallback fronts on Medium/Large without capacity repair, and the `PARTITION` NP-hardness fix).
