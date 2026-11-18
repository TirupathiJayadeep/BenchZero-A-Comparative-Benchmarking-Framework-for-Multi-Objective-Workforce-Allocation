# BENCHMARK_DESIGN.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Defines the parameter registry, instance set, generator contract, job matrix, budgets, seeds, repetitions, execution policy, logging, storage and table schemas. **All numeric parameters of the experiment are defined once, in §2.** Other documents refer to them by name.

---

## 1. Pipeline (four stages, each a pure function of the previous stage's files)

1. **generate** — build the 15 instances from `configs/instances.json`; verify fingerprints.
2. **run** — execute all jobs; store raw solutions (`results/<run>/raw/…`) and `manifest.json`.
3. **metrics** — compute reference fronts and indicators → `metrics.csv` (PARETO_METRICS).
4. **stats + report** — Friedman/Nemenyi (STATISTICAL_ANALYSIS) and tables/figures.
No stage may read anything produced by a later stage; stages 3–4 never call a solver.

## 2. Parameter registry (`configs/experiment.json`) — values are **provisional proposals** wherever the Basis column names a pending decision

| Name | Value | Meaning | Used by | Basis |
|---|---|---|---|---|
| `schema_version` | 1 | config format version | loader | ENG |
| `lambda_penalty` | 1.0 | λ in f4 (MM §5.4) | objectives | D2 |
| `feas_tol` | 1e-9 | feasibility tolerance on f4 | everywhere | D2 |
| `meta_population` | 100 | population size NSGA-II, NSGA-III, SA-GA | meta | PAPER |
| `meta_max_evaluations` | 30000 | objective evaluations per metaheuristic run (D6) | meta | D6 |
| `meta_budget_seconds` | 600 | wall-clock cap per metaheuristic run | meta | PAPER (medium/large); D6, D21 (all regimes) |
| `exact_budget_seconds` | 3600 | shared wall-clock budget per (instance, exact solver) (D5) | exact | PAPER value; semantics D5 |
| `exact_on_large` | false | exact solvers are NOT run on large instances | runner | PAPER; D21 |
| `stochastic_seeds` | [1, 2, 3] | seeds of stochastic solvers | runner | PAPER (3 seeds); D21 (values) |
| `sbx_pc` | 0.9 | SBX crossover probability (per individual) | meta | PAPER |
| `sbx_eta` | 15 | SBX distribution index | meta | D16 |
| `pm_eta` | 20 | polynomial-mutation distribution index (per-variable rate = 1/L) | meta | D16 (pm = 1/L is PAPER) |
| `das_dennis_partitions` | 6 | partitions → 28 reference directions for 3 objectives | nsga3, moead, saga | D16, D4 |
| `moead_neighbours` | 15 | neighbourhood size T | moead | D16 |
| `moead_prob_neighbor_mating` | 0.9 | δ | moead | D16 |
| `moead_nr` | 2 | max replacements per child | moead | D16 |
| `saga_T0` | 0.1 | initial SA temperature (normalized scalar scale) | saga |
| `saga_alpha` | 0.95 | geometric cooling factor per generation | saga | D16 |
| `eps_grid_size` | 7 | ε-grid points per constrained objective (g) → 49 sub-problems | milp_eps | D17 |
| `eps_delta` | 0.001 | augmentation coefficient δ | milp_eps | D17 |
| `payoff_fraction` | 0.10 | share of `exact_budget_seconds` used for the 3 payoff solves | milp_eps | D17 |
| `mip_rel_gap` | 1e-6 | HiGHS relative MIP gap passed to `scipy.optimize.milp` | milp_eps | D17 |
| `cp_workers` | 1 | CP-SAT search workers (1 ⇒ deterministic) | cp_lex | D17 |
| `cp_random_seed` | 0 | CP-SAT random seed | cp_lex | D17 |
| `quant_time_scale` | 100 | centi-hours for durations and capacities | quantize | D17 |
| `quant_cost_scale` | 100 | cents for hourly cost | quantize | D17 |
| `quant_skill_scale` | 1000 | milli-units for skills and demands | quantize | D17 |
| `hv_ref_offset` | 1.1 | HV reference point in normalized space | metrics | D7 |
| `friedman_alpha` | 0.05 | significance level (Friedman and Nemenyi) | stats | PAPER |
| `physical_cores` | null | number of **physical** CPU cores declared by the operator (Python's standard library cannot detect it); required (integer ≥ 2) whenever `parallel_workers > 1` | runner | D14 |
| `parallel_workers` | 1 | process-level parallelism (D14); must be ≤ `physical_cores` − 1 when `physical_cores` is set, otherwise must be 1 | runner | D14 |
| `job_order_seed` | 20260101 | seed of the job-order shuffle | runner | D21 |
| `profiles.smoke` | see §11 | overrides for pipeline smoke tests | cli `--smoke` | ENG |

Renamed/removed relative to the old `instances.json["experiment"]` block: `epsilon_grid_size → eps_grid_size`, `epsilon_delta → eps_delta`, `saga_T0_factor → saga_T0`, `meta_generations` removed (replaced by `meta_max_evaluations`), `lambda_penalty` 10 → 1.0 (D2), `parallel_workers` 16 → 1 (D14). The `"experiment"` key is deleted from `instances.json`.

**Basis column:** `PAPER` = value/rule stated in `BenchZero.docx`; `Dn` = value depends on decision Dn in `DECISION_REGISTER.md` and **may not be written into `configs/experiment.json` until Dn is APPROVED**; `ENG` = approval-independent engineering detail.

## 3. Instance set (15 instances) **[APPROVED D20 — the table is inherited from the existing project configuration; the paper gives only ranges]**

Regime rule: **small** n ≤ 50; **medium** 50 < n ≤ 200; **large** n > 200 (paper). K = 5 for all instances.

| ID | Regime | n | m | σ_skill | σ_demand | ρ_avail | seed |
|---|---|---|---|---|---|---|---|
| S1 | small | 10 | 3 | 0.3 | 0.2 | 0.9 | 42 |
| S2 | small | 10 | 5 | 0.6 | 0.5 | 0.8 | 43 |
| S3 | small | 25 | 8 | 0.3 | 0.5 | 0.7 | 44 |
| S4 | small | 25 | 12 | 0.9 | 0.8 | 0.6 | 45 |
| S5 | small | 50 | 15 | 0.6 | 0.5 | 0.7 | 46 |
| M1 | medium | 100 | 20 | 0.3 | 0.2 | 0.9 | 47 |
| M2 | medium | 100 | 25 | 0.6 | 0.5 | 0.7 | 48 |
| M3 | medium | 200 | 25 | 0.9 | 0.8 | 0.6 | 49 |
| M4 | medium | 200 | 30 | 0.6 | 0.5 | 0.8 | 50 |
| M5 | medium | 200 | 40 | 0.3 | 0.8 | 0.5 | 51 |
| L1 | large | 300 | 30 | 0.6 | 0.5 | 0.7 | 52 |
| L2 | large | 300 | 35 | 0.9 | 0.2 | 0.6 | 53 |
| L3 | large | 500 | 35 | 0.3 | 0.5 | 0.9 | 54 |
| L4 | large | 500 | 40 | 0.6 | 0.8 | 0.7 | 55 |
| L5 | large | 500 | 40 | 0.9 | 0.5 | 0.5 | 56 |

## 4. Generator contract (`instance/generator.py`) — preserve exactly **[APPROVED D20]**

The existing generator is **kept unchanged in behaviour** so that the 15 instances remain reproducible. Required RNG usage (`rng = np.random.default_rng(seed)`), in this exact call order inside attempt loop (`attempt = 0..99`):
1. `cost = rng.uniform(10.0, 50.0, size=n)`
2. `raw_skills = rng.lognormal(0.0, sigma_skill, size=(n, K))`; `skills = clip(raw_skills / raw_skills.max(), 0, 1)`
3. `duration = rng.uniform(2.0, 10.0, size=m)`
4. `avg = duration.mean()`; `capacity = rng.uniform(2·avg, 4·avg, size=n)`
5. `availability = rng.random(size=(n, m)) < rho_avail`
6. `raw_demand = rng.lognormal(0.0, sigma_demand, size=(m, K))`; `demand = clip(raw_demand / raw_demand.max(), 0, 1)`
7. `max_staff = max(2, n // m)`; `staffing = rng.integers(1, max_staff + 1, size=m)`
8. Sufficient-feasibility check (greedy, tasks by decreasing staffing, first eligible workers, availability and remaining capacity). If it fails: `rng = np.random.default_rng(seed + 1000·(attempt+1))` and retry; after 100 failures raise `InstanceGenerationError` (replace the old `RuntimeError`).
Allowed changes: error class, removal of `print` calls from library code, adding `validate()` (MM §2) after construction, and the fingerprint. **Forbidden:** reordering/adding RNG calls, changing distributions or constants.

**Golden fingerprints.** Phase 1 first runs the *existing unchanged* generator and stores `tests/golden/instance_fingerprints.json` (id → SHA-256 of the canonical bytes: for each array in the order cost, capacity, skills, availability, demand, duration, staffing: `np.ascontiguousarray(a).tobytes()` preceded by dtype string and shape). A test asserts that the refactored generator reproduces every fingerprint.

**Diagnostic (not a gate):** `has_nontrivial_front(instance)` (random 200 solutions) is reported per instance in the manifest; its result never changes an instance. Known characteristic to state in the paper: worker cost is generated independently of skill.

**Interpretation of `skills` and `demand` (D1, approved with changes 2026-11-16):** the generated arrays are read as additive skill capacities and total demands in common units (MATHEMATICAL_MODEL §5.3). D1 changes no generator formula; the generator itself remains subject to D20.

## 5. Job matrix

| Solver key | Instances | Seeds | Runs |
|---|---|---|---|
| `greedy_cost`, `list_balance` | all 15 | none | 15 + 15 |
| `milp_eps`, `cp_lex` | S1–S5, M1–M5 (10 instances) | none | 10 + 10 |
| `milp_eps`, `cp_lex` on L1–L5 | — | — | **not executed**; the runner writes a `NOT_RUN` record (termination `"exact_on_large=false"`) → 5 + 5 records |
| `nsga2`, `nsga3`, `moead`, `saga` | all 15 | 1, 2, 3 | 4 × 15 × 3 = 180 |
Totals: 230 executed runs + 10 NOT_RUN records = 240 records. Sequential worst-case wall-clock (arithmetic upper bound, not a prediction): exact 20 × 3,600 s = 20 h; metaheuristics 180 × 600 s = 30 h; heuristics negligible ⇒ ≤ 50 h.
A stochastic run's identity is `(instance, solver, seed)`. Seeds are the same set for all stochastic solvers.

## 6. Budgets and termination **[APPROVED D5, D6]**

| Family | Budget rule |
|---|---|
| heuristics | no budget; wall-clock recorded; if > `meta_budget_seconds` the runner logs a warning (no abort) |
| metaheuristics | `meta_max_evaluations` evaluations **and** `meta_budget_seconds` wall-clock cap (ALGORITHM_DESIGN §5.1) |
| exact | `exact_budget_seconds` shared by all sub-solves of the run, roll-forward allocation (ALGORITHM_DESIGN §6.3, §7.2) |
Runner wall-clock overshoot tolerance for acceptance: metaheuristics ≤ cap + 5 s + 10 %; exact ≤ budget + 10 s.

## 7. Execution policy **[APPROVED D14, D21]**

1. Build the job list (all 240 records), then shuffle with `np.random.default_rng(job_order_seed)` so that no solver is systematically run first/last (thermal/drift bias). NOT_RUN records are written immediately.
2. `parallel_workers` processes (`multiprocessing`, start method `spawn`); each job in a fresh worker call; each process sets `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` **before importing numpy**. Constraint (D14): `parallel_workers ≤ physical_cores − 1` (and `parallel_workers = 1` if `physical_cores` is null; violation ⇒ `ConfigError`); the manifest records `parallel_workers`, `physical_cores`, `cpu_count_logical`, and the flag `runtime_comparison_valid = True` only if the constraint holds. Runtime tables must state the value used.
3. Runner wrapper `execute_job(job)`: catches **every** exception, converts it to an ERROR `SolverResult` (traceback in metadata), always writes the record, logs it, and continues.
4. `--resume`: skip jobs whose `.npz` + parseable `.json` exist; never overwrite completed runs unless `--force`.
5. Heuristic/exact solvers are deterministic: one run, `seed = None`.
6. No solver may read the wall-clock cap of another solver, share caches across runs, or receive extra preprocessing; all receive the same `WAPInstance` object content.

## 8. Logging, manifest, storage

- Logging: stdlib `logging`, JSON-lines file `logs/run.jsonl`, one object per event with keys `ts` (ISO-8601 UTC), `level`, `event` ∈ {`run_start`, `job_start`, `job_end`, `job_error`, `run_end`}, `run_id`, `instance`, `solver`, `seed`, `status`, `runtime_wall_s`, `message`. Console output mirrors `job_end` lines.
- Manifest (`manifest.json`): schema in REPRODUCIBILITY §3.
- Raw storage layout and atomic writes: SYSTEM_ARCHITECTURE §9.
- `runs_index.csv` columns: `run_id, instance_id, regime, solver, family, seed, status, termination_reason, n_solutions, n_feasible, feasibility_rate, evaluations, runtime_wall_s, runtime_cpu_s, model`.

## 9. `metrics.csv` schema (one row per record, 240 rows in the official run)

`instance_id, regime, n, m, solver, family, seed, status, not_run, error, n_solutions, n_feasible, feasibility_rate, front_size, ref_front_size, hv_abs_norm, hv_rel, igd_plus, eps_plus, spread, runtime_wall_s, runtime_cpu_s, evaluations, model`
`front_size` = |A| (non-dominated feasible). Records with `not_run = True` have `runtime_wall_s = runtime_cpu_s = NaN` and are excluded from every runtime aggregate (the paper's "—" cells); `ERROR` records keep their measured runtimes but are listed separately in the report. Aggregated table (`metrics_by_instance_solver.csv`): for each (instance, solver) the **mean over seeds** of `hv_rel`, `igd_plus`, `eps_plus`, `spread`, `runtime_wall_s`, plus `hv_rel_std`, `hv_rel_min`, `hv_rel_max`, `n_seeds` (1 for deterministic solvers; std = 0.0, documented).

## 10. Fairness rules (checked by tests/acceptance)

1. Identical instance content for all solvers (fingerprint recorded per run).
2. Identical objective code (`model.objectives`) for rescoring everyone; no solver-specific scoring.
3. Feasibility reported separately (`feasibility_rate`); infeasible outputs never enter fronts.
4. Equal evaluation budget for the four metaheuristics (D6); equal operator implementation (pymoo operators).
5. Exact solvers' guarantee statements restricted per RESEARCH_SPECIFICATION §5; their model restrictions (proxy / quantization) are listed in the report's solver table.
6. No tuning per instance; all parameters fixed in §2.

## 11. Smoke profile (pipeline validation only — results must never be reported)

`profiles.smoke`: `instance_ids = [S1, S2, M1]`, `stochastic_seeds = [1]`, `meta_max_evaluations = 2000`, `meta_budget_seconds = 30`, `exact_budget_seconds = 60`, `parallel_workers = 1`. `manifest.profile = "smoke"`; `report` stamps every table/figure with "SMOKE RUN — NOT FOR PUBLICATION" and refuses to write `paper_tables/`.

## 12. Expected outputs of the official run (names fixed)

`results/<run>/manifest.json, config_used.json, integrity.json, runs_index.csv, raw/**, logs/run.jsonl, metrics.csv, metrics_by_instance_solver.csv, stats/*, report/*` (see STATISTICAL_ANALYSIS §8 and TESTING §9).

## 13. Mapping of the paper's tables and figures to generated artefacts **[APPROVED D19]**

| Paper item | Generated from | Content |
|---|---|---|
| Table 2 (solver portfolio) | static + `solvers/registry.py` | family, mechanism, guarantee wording (RESEARCH_SPECIFICATION §5.1) and the model solved by exact solvers |
| Table 3 (indicators and runtime by regime) | `metrics_by_instance_solver.csv` | per regime × solver: mean HV_rel, runtime (and IGD⁺/ε⁺/spread/feasibility rate in supplementary columns); "—" for not-run |
| Table 4 (mean Friedman ranks) | `stats/mean_ranks.csv` | mean ranks, N, k, imputed cells flagged |
| Figure 2 | `metrics.csv` | mean runtime vs n, log–log, all solvers present (not-run excluded) |
| Figure 3 | `metrics_by_instance_solver.csv` | HV_rel vs runtime for medium instances |
| Figure 4 | stored raw fronts of instance **M1** (n = 100) | f1–f2 projection of the fronts of `milp_eps`, `nsga3`, `greedy_cost`, `list_balance` (the solvers named in the paper's legend) |
| Figure 5 | `stats/nemenyi.json` | critical-difference diagram |
Table 1 (literature positioning) is not generated.
