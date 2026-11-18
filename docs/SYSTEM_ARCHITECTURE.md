# SYSTEM_ARCHITECTURE.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Defines the package layout, module responsibilities, class/function contracts, data structures, dependency rules, error handling and file formats. Formulas live in `MATHEMATICAL_MODEL.md`; algorithms in `ALGORITHM_DESIGN.md`; metrics in `PARETO_METRICS.md`; parameter values in `BENCHMARK_DESIGN.md` §2.

---

## 1. Principles
1. Pure Python package, no frameworks. Allowed runtime dependencies: `numpy`, `scipy`, `pandas`, `matplotlib`, `pymoo`, `ortools`. Dev-only: `pytest`. **Not allowed:** pulp, highspy (use `scipy.optimize.milp`, which calls HiGHS and accepts linear models only — **backend choice [APPROVED D18]**), scikit-posthocs, seaborn, any web/ORM library.
2. One responsibility per module; dependencies flow in one direction (§3).
3. **The adapter layer rescoring rule:** every solver result is rescored with `model.objectives` on the original instance. Solver-internal objective values are never stored as results.
4. All randomness comes from an explicit seed; no hidden global state besides the documented reseeding of NumPy's global RNG inside metaheuristic runs.
5. All parameters come from `configs/experiment.json` (loaded once into an immutable `ExperimentConfig`); no magic numbers in algorithm code.
6. Raw solutions are persisted; metrics, statistics and reports are **pure functions of stored raw data** and can be recomputed without re-running solvers.

## 2. Repository layout (target)

```
BenchZero/
├── BenchZero.docx                      # paper — read-only for the agent
├── configs/
│   ├── instances.json                  # 15 instance definitions ONLY (existing; "experiment" block removed in Phase 0)
│   └── experiment.json                 # all experiment parameters (BENCHMARK_DESIGN §2)
├── benchzero/
│   ├── __init__.py                     # __version__
│   ├── errors.py                       # exception hierarchy
│   ├── config.py                       # ExperimentConfig (frozen dataclass), load_experiment_config()
│   ├── instance/
│   │   ├── instance.py                 # WAPInstance
│   │   ├── generator.py                # generate_instance, generate_all_instances
│   │   └── fingerprint.py              # instance_fingerprint (SHA-256)
│   ├── model/
│   │   ├── objectives.py               # f1..f4, evaluate, evaluate_batch
│   │   └── feasibility.py              # check_structure, is_feasible, feasibility_report
│   ├── pareto/
│   │   ├── dominance.py                # dominates, non_dominated_mask, non_dominated_set, union, dedupe
│   │   └── archive.py                  # Archive (non-dominated feasible archive)
│   ├── solvers/
│   │   ├── base.py                     # enums, SolverResult, SolverAdapter
│   │   ├── registry.py                 # SOLVER_KEYS, make_solver(key, cfg)
│   │   ├── heuristics/{greedy_cost.py, list_balance.py}
│   │   ├── meta/{common.py, nsga2.py, nsga3.py, moead.py, saga.py}
│   │   └── exact/{quantize.py, milp_eps.py, cp_lex.py}
│   ├── metrics/
│   │   ├── reference_front.py          # build_reference_front
│   │   ├── normalization.py            # Normalizer
│   │   ├── hypervolume.py              # hv_3d
│   │   ├── igd_plus.py                 # igd_plus
│   │   ├── epsilon_indicator.py        # eps_plus
│   │   ├── spread.py                   # spread_3d
│   │   └── compute.py                  # RunSummary, compute_metrics_table(summaries, cfg, solver_subset=None) -> DataFrame
│   ├── benchmark/
│   │   ├── jobs.py                     # Job dataclass, build_job_list
│   │   ├── runner.py                   # run_jobs (multiprocessing, resumable)
│   │   ├── storage.py                  # save_run / load_run / load_summaries(run_dir) -> list[RunSummary], index CSV
│   │   ├── manifest.py                 # build_manifest (environment capture)
│   │   └── logging_setup.py            # JSON-lines logging
│   ├── stats/
│   │   ├── ranking.py                  # rank_matrix, mean_ranks
│   │   ├── friedman.py                 # friedman_test
│   │   ├── nemenyi.py                  # critical_difference, pairwise_nemenyi
│   │   └── analysis.py                 # run_statistical_analysis(metrics_df) -> StatsResult
│   ├── reporting/
│   │   ├── tables.py                   # CSV/Markdown/LaTeX tables
│   │   ├── figures.py                  # runtime plot, HV-vs-time plot, front projections, CD diagram
│   │   └── report.py                   # build_report(run_dir)
│   └── cli.py                          # argparse entry point: python -m benchzero <command>
├── tests/                              # see TESTING_STRATEGY.md
├── results/                            # run outputs (git-ignored)
├── requirements.txt                    # lower bounds
├── requirements.lock                   # exact versions from Phase 0 (pip freeze of the working env)
└── docs/                               # this blueprint: 12 specification documents + DECISION_REGISTER.md (+ audit/); old docs/SPEC.md deleted in Phase 0A
```

## 3. Dependency rules (explicit allowed-import table; enforced by test AR-01)

| Package | May import (internal) |
|---|---|
| `errors` | — |
| `config` | `errors` |
| `instance` | `errors`, `config` |
| `model` | `instance`, `errors`, `config` |
| `pareto` | `errors` (NumPy only otherwise) |
| `solvers` | `instance`, `model`, `pareto`, `config`, `errors` |
| `metrics` | `pareto`, `config`, `errors` |
| `stats` | `config`, `errors` (NumPy/pandas/SciPy otherwise) |
| `benchmark` | `instance`, `model`, `solvers`, `metrics` (for `RunSummary`), `config`, `errors` |
| `reporting` | `stats`, `metrics`, `benchmark.storage`, `config`, `errors` |
| `cli` | any of the above |

Any import not in this table is forbidden — notably `solvers` → `metrics`/`stats`/`benchmark`/`reporting`; `metrics` → `solvers`/`model`/`benchmark`; `model` → `solvers`; `pareto` → anything internal except `errors`; any module → `cli`. No import cycles. `RunSummary` (in `metrics/compute.py`) is a plain dataclass: `instance_id, solver, family (str), seed, status (str), feasible_F3 (ndarray (M,3)), n_solutions, n_feasible, runtime_wall_s, runtime_cpu_s, evaluations, model, not_run (bool), error (bool)`; `benchmark/storage.py` converts stored `SolverResult` files into `RunSummary` objects so that metrics never see solver types.

## 4. Core data structures

### 4.1 `WAPInstance` (frozen dataclass, `eq=False`)
Fields: `id: str, n: int, m: int, K: int, cost: ndarray(n,), capacity: ndarray(n,), skills: ndarray(n,K) (additive skill capacities, MM §5.3), availability: ndarray(n,m) bool, demand: ndarray(m,K), duration: ndarray(m,), staffing: ndarray(m,) int, seed: int, config: dict`.
Methods: `validate()`, `summary() -> str`, `to_dict() -> dict` (includes fingerprint), `regime -> str` (`"small"` if n ≤ 50, `"medium"` if 50 < n ≤ 200, else `"large"`).
Must fix the defect in the existing class (nested `__dataclass_params__` has no effect): use `@dataclasses.dataclass(frozen=True, eq=False)`.

### 4.2 Enums (in `solvers/base.py`) **[APPROVED D21]**
```python
class Family(str, Enum):       EXACT="exact"; HEURISTIC="heuristic"; METAHEURISTIC="metaheuristic"
class RunStatus(str, Enum):    COMPLETED; TIME_LIMIT; NO_FEASIBLE_FOUND; INFEASIBLE_INSTANCE; NOT_RUN; ERROR
class PointStatus(str, Enum):  OPTIMAL; FEASIBLE; INFEASIBLE; UNKNOWN; MODEL_INVALID; TIME_LIMIT   # exact sub-solves
```
`RunStatus` meanings: COMPLETED = ran to its natural/evaluation limit; TIME_LIMIT = stopped by wall-clock cap; NO_FEASIBLE_FOUND = finished but returned zero feasible solutions; INFEASIBLE_INSTANCE = exact backend proved the instance has no feasible assignment; NOT_RUN = deliberately skipped (exact on large instances); ERROR = exception captured (traceback in metadata).

**Status precedence rule (applies to every solver; single definition):** (1) an exception ⇒ ERROR; (2) a deliberate skip ⇒ NOT_RUN; (3) an exact backend proof that the instance has no feasible assignment ⇒ INFEASIBLE_INSTANCE; (4) the run was **stopped by a limit** (wall-clock cap or exhausted shared budget before all planned work was attempted) ⇒ TIME_LIMIT, **even if no feasible solution was found**; (5) the run ended normally (evaluation budget reached / all planned sub-problems attempted) with zero feasible solutions ⇒ NO_FEASIBLE_FOUND; (6) otherwise COMPLETED. Whether a front is empty is always read from `n_feasible == 0`, never from the status. Exact per-sub-problem outcomes use `PointStatus`.

### 4.3 `SolverResult` (dataclass)
```python
@dataclass
class SolverResult:
    instance_id: str
    solver: str                      # registry key, e.g. "nsga3"
    family: Family
    seed: int | None
    X: list[np.ndarray]              # bool (n,m) per returned solution (feasible AND infeasible, if any)
    F: np.ndarray                    # (N,4) float64 [f1,f2,f3,f4], produced by rescoring
    feasible: np.ndarray             # (N,) bool  (f4 <= feas_tol)
    status: RunStatus
    runtime_wall_s: float
    runtime_cpu_s: float
    evaluations: int | None          # objective evaluations (None for exact)
    termination_reason: str          # e.g. "eval_budget", "time_cap", "all_points_done"
    model: str | None                # exact only: "milp_mad_proxy" | "cp_true_std_quantized"
    points: list[dict] | None        # exact only: per-subproblem records (see below)
    metadata: dict                   # JSON-serializable solver notes
```
Derived (properties): `n_solutions`, `feasible_F3 -> (M,3)` = (f1,f2,f3) of feasible rows, `front_F3 -> (P,3)` = non-dominated subset of `feasible_F3` (deduplicated), `feasibility_rate = feasible.mean()` (0 if N = 0).
Exact per-point record: `{"point_id": str, "status": PointStatus.value, "objective": float|None, "dual_bound": float|None, "mip_gap": float|None, "wall_s": float, "eps": [..]|None, "order": [..]|None, "termination": str}`.
Metaheuristic results contain **only archive members** in X/F (all feasible, non-dominated); the fraction of feasible members of the final population goes to `metadata["final_population_feasible_fraction"]`. Heuristic results contain exactly one row (possibly infeasible).

### 4.4 `ExperimentConfig` (frozen dataclass)
One attribute per entry of `BENCHMARK_DESIGN.md` §2. Loader validates types/ranges and raises `ConfigError`. `config_hash()` returns SHA-256 of the canonical JSON (sorted keys).

### 4.5 `Job`
`Job(instance_id: str, solver: str, seed: int | None, budget_s: float, run_id: str)`; `run_id = f"{instance_id}__{solver}__s{seed if seed is not None else 'NA'}"`.

## 5. Solver adapter contract

```python
class SolverAdapter(ABC):
    key: str; display_name: str; family: Family
    def __init__(self, cfg: ExperimentConfig): ...
    def run(self, instance: WAPInstance, budget_s: float, seed: int | None) -> SolverResult:   # FINAL, not overridden
        """Template method: start timers → try self._solve(...) → structural check of every X
           → rescore with model.objectives → set feasible mask → fill runtimes → return.
           Any exception inside _solve ⇒ RunStatus.ERROR result (empty X/F), traceback in metadata, no re-raise."""
    @abstractmethod
    def _solve(self, instance, budget_s, seed) -> RawSolve: ...
```
`RawSolve` = small dataclass `(X_list, status, evaluations, termination_reason, model, points, metadata)`; `run()` converts it to `SolverResult`. Subclasses never compute final objective values.

Mapping to the paper: the paper's layer (3) *Execution Manager* (enforces wall-clock/evaluation budgets, gathers telemetry) is realised by `benchmark/runner.py` together with `SolverAdapter.run`; the paper's contract `solve(instance, budget) -> ParetoSet` corresponds to `SolverAdapter.run(instance, budget_s, seed) -> SolverResult` (`SolverResult` is a superset of a Pareto set; the extra `seed` argument is needed for reproducibility).

Rules:
- `seed` must be `None` for deterministic solvers (heuristics, exact); stochastic solvers raise `ConfigError` if `seed is None`.
- `run()` must never raise for solver-internal failures; it **must** raise `StructuralViolationError` if a solver returns an X violating C2/C4 (that is a bug to fix, not a result) — the runner records it as ERROR with the traceback, and acceptance requires zero such errors.
- Wall-clock time uses `time.perf_counter()`; CPU time uses `time.process_time()`.

Registry: `SOLVER_KEYS = ("milp_eps","cp_lex","greedy_cost","list_balance","nsga2","nsga3","moead","saga")`; `make_solver(key, cfg) -> SolverAdapter`; `DISPLAY_NAMES` maps keys to the paper's labels (RESEARCH_SPECIFICATION §3). Order of `SOLVER_KEYS` is the canonical column order in all tables.

## 6. Module contracts (inputs → outputs → errors)

| Module / function | Input | Output | Raises |
|---|---|---|---|
| `generator.generate_instance(cfg_dict)` | dict with id,n,m,K,sigma_skill,sigma_demand,rho_avail,seed | `WAPInstance` | `InstanceGenerationError` after 100 failed attempts |
| `fingerprint.instance_fingerprint(inst)` | instance | hex SHA-256 of all arrays in canonical byte order | — |
| `objectives.evaluate(inst, X, lam)` | bool/0-1 (n,m) | float64 (4,) | `StructuralViolationError` on shape/binary/availability |
| `objectives.evaluate_batch(inst, Xs, lam)` | (P,n,m) | (P,4) | same |
| `feasibility.check_structure(inst, X)` | X | None | `StructuralViolationError` |
| `feasibility.is_feasible(inst, X, lam, tol)` | X | bool | — |
| `feasibility.feasibility_report(inst, X, lam)` | X | dict (U, V, per-constraint counts, max load, f4) | — |
| `dominance.non_dominated_mask(F, unique=False)` | (N,d) | bool (N,) | `ValueError` on NaN/inf or ndim ≠ 2 |
| `dominance.union(*fronts, unique=True)` | (Ni,d) arrays | non-dominated union | — |
| `Archive(dim=3, cap=None)` | — | `.update(F, payload)`, `.F`, `.payload` | — |
| `storage.save_run(run_dir, inst, result)` / `load_run(run_dir, run_id)` | | files / `SolverResult` | `StorageError` on missing/corrupt file |
| `metrics.compute.compute_metrics_table(summaries, cfg, solver_subset=None)` | `list[RunSummary]` (pure, no file access) | `DataFrame` (BENCHMARK_DESIGN §9) | `MetricsError` |
| `benchmark.storage.load_summaries(run_dir)` | run directory | `list[RunSummary]` | `StorageError` |
| `stats.analysis.run_statistical_analysis(df)` | metrics table | `StatsResult` (STATISTICAL_ANALYSIS §8) | `StatsError` |
| `reporting.report.build_report(run_dir)` | stored runs + metrics + stats | files under `report/` | `ReportError` |

## 7. Exception hierarchy (`errors.py`)
`BenchZeroError` ⊃ `ConfigError`, `InstanceValidationError`, `InstanceGenerationError`, `StructuralViolationError`, `StorageError`, `MetricsError`, `StatsError`, `ReportError`, `SolverError` (exact backend failures that are not statuses). Messages must name the offending field/file/instance id.

## 8. CLI (`python -m benchzero <command>`)

| Command | Arguments | Effect |
|---|---|---|
| `generate` | `--instances configs/instances.json` | generate all, print summary + fingerprints |
| `run` | `--config configs/experiment.json --instances … --solvers a,b --instance-ids S1,S2 --out results/<run_name> [--smoke] [--resume] [--force] [--dry-run]` | execute jobs; write raw runs + manifest; `--dry-run` prints the job table (record count per solver/instance, NOT_RUN records) and executes nothing |
| `metrics` | `--run-dir results/<run_name>` | write `metrics.csv` |
| `stats` | `--run-dir …` | write `stats/*.json|csv` |
| `report` | `--run-dir …` | write `report/` tables + figures |
| `verify` | `--run-dir …` | integrity check: recompute SHA-256 of every file listed in `integrity.json`; recompute metrics and stats from the raw files into a temporary directory and require byte-identical `metrics.csv` and `stats/*.json`; exit code 4 on any mismatch |
| `all` | same as run + metrics + stats + report + verify | convenience |
Exit codes: 0 success; 2 config/usage error; 3 any run ended in ERROR; 4 integrity check failed.

## 9. On-disk formats

```
results/<run_name>/
├── manifest.json                       # BENCHMARK_DESIGN §8 / REPRODUCIBILITY §3
├── config_used.json                    # exact experiment config + instances JSON copy
├── integrity.json                      # SHA-256 of every raw/derived file (REPRODUCIBILITY §8)
├── runs_index.csv                      # one row per run (run_id, instance, solver, seed, status, runtime_wall_s, …)
├── raw/<instance_id>/<solver>__s<seed|NA>.npz     # arrays: X_packed (N, ceil(n*m/8)) uint8 [np.packbits of flattened bool], F (N,4) float64, feasible (N,) bool
├── raw/<instance_id>/<solver>__s<seed|NA>.json    # scalar fields of SolverResult + points + metadata (UTF-8, sort_keys)
├── logs/run.jsonl                      # JSON-lines log
├── metrics.csv
├── stats/…                             # STATISTICAL_ANALYSIS §8
└── report/…                            # tables + figures
```
`save_run` writes to a temporary file then `os.replace` (atomic). `load_run(save_run(r))` must reproduce `X`, `F`, `feasible` bit-exactly. A run is considered **done** for `--resume` iff both its `.npz` and `.json` exist and the JSON parses.

## 10. Error-handling policy
- Configuration problems → fail fast before any run.
- Solver exceptions → captured as ERROR runs; the runner continues; exit code 3 at the end; report lists all ERROR runs prominently.
- Missing/corrupt files in `metrics`/`stats`/`report` → raise with the path; never substitute defaults.
- Empty result (no feasible solution): legitimate outcome → metrics follow PARETO_METRICS §8 (empty-set rules), not exceptions.
- No `except Exception: pass` anywhere; every catch logs the instance/solver/seed.
