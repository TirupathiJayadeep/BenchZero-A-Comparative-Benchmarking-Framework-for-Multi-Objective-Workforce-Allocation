# REPRODUCIBILITY.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


What must be recorded, controlled and verified so that every number in the paper can be regenerated and audited. Parameters: `BENCHMARK_DESIGN.md` §2. Storage layout: `SYSTEM_ARCHITECTURE.md` §9.

---

## 1. Reproducibility levels (state them in the paper's methods section)

| Level | Meaning | Guaranteed for |
|---|---|---|
| L1 bit-exact | identical bytes of raw solutions and `metrics.csv` on the same machine/environment | heuristics; metaheuristics (same seed, same library versions); `cp_lex` when no stage ended by time limit |
| L2 value-exact | identical objective values of OPTIMAL exact points; the assignment matrix X may differ among alternative optima | `milp_eps`, `cp_lex` |
| L3 statistical | same conclusions within seed variability on other hardware/library versions | everything, including time-cap-dependent runs |
Runs that ended by `TIME_LIMIT` depend on machine speed and are L3 only; the report lists them.

## 2. Seeds and random-number policy (seed values 1, 2, 3 and the 3-seed count: count PAPER-DERIVED, values **[APPROVED D21]**)

1. Instances: seeds in `configs/instances.json` (42–56); generator uses `np.random.default_rng(seed)` with the retry rule of BENCHMARK_DESIGN §4.
2. Stochastic solvers: `stochastic_seeds = [1, 2, 3]`. A run starts with `np.random.seed(seed)` and `random.seed(seed)`; custom algorithms draw only from `np.random` (ALGORITHM_DESIGN §1.5a). Do not run two stochastic solvers in threads of one process.
3. CP-SAT: `random_seed = cp_random_seed`, `num_workers = cp_workers`.
4. Job order shuffle: `job_order_seed`.
5. Tests: fixed seeds only.
6. Seeds are stored in every run record; no seed is derived from time or process id.

## 3. Manifest (`manifest.json`) — required fields

```
schema_version, blueprint_version ("1.0"), run_name, profile ("official"|"smoke"), created_utc, start_utc, end_utc, total_wall_s,
git_commit, git_dirty (bool), config_hash, instances_hash (SHA-256 of canonical instances.json),
instance_fingerprints {id: sha256}, nontrivial_front_diagnostic {id: bool},
python_version, platform, machine, processor, cpu_count_logical, physical_cores (from config), parallel_workers, runtime_comparison_valid (bool),
packages {numpy, scipy, pandas, matplotlib, pymoo, ortools, pytest versions}, requirements_lock_sha256,
env_vars {OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS},
solver_notes {"milp_eps": "scipy.optimize.milp exposes no thread-count option; HiGHS may use several threads", "cp_lex": "cp_workers=<value>, random_seed=<value>"},
counts {records, executed, not_run, error}, exit_code,
decision_register_sha256, approved_decisions (list of decision ids with the dates from the Approval Record, read at run start)
```
`git_dirty = true` is allowed only for smoke runs; the official run must be made from a clean commit (acceptance AC-G-9 additionally requires it).

## 4. Environment pinning
- `requirements.lock` from `pip freeze` in Phase 0; the official run must use exactly this environment (hash recorded).
- Python version recorded; major/minor must not change between smoke validation and official run.
- pymoo API facts verified in Phase 0 are written into the environment report committed with the repo (`docs/ENVIRONMENT_REPORT.md`).

## 5. Parallelism and timing validity **[APPROVED D14, D18]**
- Process-level parallelism only (`multiprocessing`, start method `spawn`); each worker sets single-thread numerics **before importing numpy**.
- `parallel_workers ≤ physical_cores − 1`; otherwise `ConfigError`. The flag `runtime_comparison_valid` is true only when this holds. Runtime tables and figures must print `parallel_workers` and `physical_cores`.
- No other CPU-heavy process should run during the official experiment (operator responsibility; note it in the report).
- Both wall-clock and CPU time are stored for every run.

## 6. Determinism by solver

| Solver | Deterministic given | Caveats to disclose |
|---|---|---|
| greedy_cost, list_balance | instance | none |
| nsga2, nsga3 | instance, seed, pymoo/numpy versions | pymoo internal sorting; time cap can shorten a run (status TIME_LIMIT) |
| moead, saga | instance, seed, numpy/pymoo operator versions | same |
| milp_eps | instance, HiGHS build, options | HiGHS thread count not controllable through SciPy; time limits make FEASIBLE/TIME_LIMIT results machine dependent |
| cp_lex | instance, `cp_workers = 1`, `random_seed` | time-limited stages are machine dependent; more workers would break determinism |

## 7. Floating point and tolerances
float64 everywhere; feasibility tolerance `feas_tol = 1e-9`; duplicate tolerance rtol 1e-9, atol 1e-12; ranking ties after rounding to 12 decimals; test tolerances stated per test. Never compare floating results with `==` except where the documents say exact (integers, ranks).

## 8. Integrity and verification
- `integrity.json` (written at the end of `run`, `metrics`, `stats`, `report`): relative path → SHA-256 for every raw `.npz`/`.json`, `metrics.csv`, `metrics_by_instance_solver.csv`, `stats/*`.
- `python -m benchzero verify --run-dir <dir>`: (1) recompute SHA-256 of every file in `integrity.json`; (2) recompute metrics and stats from the raw files into a temporary directory; (3) require byte-identical `metrics.csv` and identical `stats/*.json`; exit code 0 on success, 4 otherwise, listing the first mismatching file.
- Raw files are never modified after writing; `--force` re-runs write new files and update `integrity.json`.

## 9. How to reproduce the official experiment
1. `git checkout <commit recorded in manifest>`; create a virtual environment; `pip install -r requirements.lock`.
2. `python -m benchzero generate` → fingerprints must equal the manifest's.
3. `python -m benchzero run --config configs/experiment.json --out results/<name>` (≈ up to 50 h sequential worst case, BENCHMARK_DESIGN §5).
4. `python -m benchzero metrics|stats|report --run-dir results/<name>`; `python -m benchzero verify --run-dir results/<name>`.
5. Compare against the archived original run: L1 for heuristics/metaheuristics/`cp_lex` (non-time-limited), L2 for exact objective values, L3 otherwise.

## 10. Disclosures required in the paper's methods section
Instance generator and seeds; parameter table (BENCHMARK_DESIGN §2); solver library versions; evaluation-based budget for metaheuristics and shared budget for exact solvers; the f2 proxy and quantization models of the exact solvers and what is guaranteed; ε-grid size; hardware, `parallel_workers`, `physical_cores`; the imputation convention for not-run exact solvers and sensitivity analyses; the fact that cost is generated independently of skill; the reference-front construction and normalization.

## 11. Known limitations to state explicitly
HiGHS threading; machine-dependent time-limited results; synthetic instances only; 15 designed (not randomly sampled) instances; exact fronts are samples (49 ε-points; ≤ 6 lexicographic points), not proven complete Pareto sets.
