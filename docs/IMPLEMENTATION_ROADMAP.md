# IMPLEMENTATION_ROADMAP.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Sequential build plan. **Do not start a phase until all its prerequisites meet their completion criteria AND every decision in its decision gate is APPROVED or PAPER-DERIVED in `DECISION_REGISTER.md` (§5 gate matrix). At package version 1.2 only D1 is approved (with changes) and no phase gate is fully satisfied, so only Phase 0A, the free part of Phase 1 (`errors.py`, `fingerprint.py`) and Phase 3 may start.** Gates are cumulative: a phase whose prerequisite phase is still blocked is blocked too. If a gate decision is PENDING, stop, file a Decision Request and do not write a provisional version. Each phase ends with a progress report (format in `ANTIGRAVITY_MASTER_INSTRUCTIONS.md` §9.1) and a commit tagged `phase-NN-done`. Test IDs: `TESTING_STRATEGY.md`. Acceptance IDs: `ACCEPTANCE_CRITERIA.md`. Parameter names: `BENCHMARK_DESIGN.md` §2.

Dependencies (authoritative table below): P1 needs P0; P2 needs P1; P3 needs only `errors.py` from P1 (it is dimension-agnostic and imports nothing else internal); P4 needs P2 and P3; P5 needs P4; P6 needs P3; P7 needs P4 and P6; P8 needs P7; P9 and P10 need P2 and P4; P11 needs P5, P6, P8, P9, P10; P12 needs P6; P13 needs P11 and P12; P14 needs P13; P15 needs P14 and author approval. Build in numerical order 0, 1, 2, …, 15.

| Phase | Title | Depends on | Decision gate (pending decisions that must be APPROVED first; see DECISION_REGISTER §5) |
|---|---|---|---|
| 0 | Repository hygiene, environment, configs | — | 0A: none · 0B: D2, D4, D5, D6, D7, D14, D16, D17, D21 |
| 1 | Errors, config loader, instances, golden fingerprints | 0 | D20, D21 (only `errors.py` and `fingerprint.py` are free) |
| 2 | Model: objectives and feasibility | 1 | D1, D2, D4 |
| 3 | Pareto utilities and archive | 1 (`errors.py` only) | none |
| 4 | Solver interface, result types, registry | 2, 3 | D3, D21 |
| 5 | Heuristics (Greedy-Cost, List-Balance) | 4 | D16, D21 |
| 6 | Metrics (normalizer, HV, IGD⁺, ε⁺, spread, reference front) | 3 | D4, D7, D9, D21 |
| 7 | Metaheuristic core and NSGA-II | 4, 6 | D2, D4, D6, D10, D13, D16 |
| 8 | NSGA-III, MOEA/D, SA-GA | 7 | D2, D4, D6, D10, D13, D16 |
| 9 | MILP + augmented ε-constraint | 4, 2 | D1, D3, D4, D5, D17, D18 |
| 10 | CP model with lexicographic ordering | 4, 2 | D1, D3, D4, D5, D17 |
| 11 | Benchmark runner, storage, manifest, logging, CLI | 5, 6, 8, 9, 10 | D5, D6, D14, D18, D21 |
| 12 | Statistics | 6 | D4, D12, D19 |
| 13 | Reporting | 11, 12 | D3, D19 |
| 14 | Smoke run and system acceptance | 13 | all decisions of Phases 2–13 |
| 15 | Official experiment and hand-off | 14 + author approval | **all** of D1–D21 resolved |

(Paper-derived decisions D8, D11 mechanism and D15 are never gates.) Phase 3 is dimension-agnostic and approval-independent; Phase 0 is split: **0A** (no gate) and **0B** (gated).

---

## Phase 0 — Repository hygiene, environment, configs (0A immediately; 0B gated)
**Decision gate:** 0A none; 0B requires D2, D4, D5, D6, D7, D14, D16, D17, D21 APPROVED (every parameter whose Basis in BENCHMARK_DESIGN §2 names a decision).
**Files to create/modify:** 0A — `.gitignore`, `pytest.ini`, `requirements.txt`, `requirements.lock`, `docs/` (copy the 13 canonical documents and `audit/`; delete old `docs/SPEC.md`), `docs/ENVIRONMENT_REPORT.md`. 0B — `configs/experiment.json`, `configs/instances.json` (remove `"experiment"` key).
**Prerequisites:** none for 0A; 0B needs its decision gate.
**Tasks (0A):**
1. `git init` if no repository exists; commit the untouched upload; tag `baseline-pre-blueprint`.
2. Create a virtual environment; install `numpy scipy pandas matplotlib pymoo ortools pytest pytest-cov`; write lower-bound `requirements.txt`; write `requirements.lock` from `pip freeze`; remove pulp, highspy, scikit-posthocs, seaborn if present.
3. Write `pytest.ini` registering markers `slow`, `solver`, `integration`.
4. Run the existing 6 tests once and record the result in the report (baseline; they are expected to be superseded).
5. Record pymoo, scipy, ortools, numpy versions and verify the **seven facts** the design relies on; write each as "F1 confirmed/refuted" etc. in `docs/ENVIRONMENT_REPORT.md`:
   - **F1** `scipy.optimize.milp` accepts the options `time_limit` and `mip_rel_gap`.
   - **F2** its result object exposes `status`, `x`, `mip_gap`, `mip_dual_bound` (values may be `None`).
   - **F3** `pymoo` `PolynomialMutation(prob, prob_var, eta)`: `prob` = per-individual probability, `prob_var` = per-variable probability.
   - **F4** `pymoo` `SBX(prob, eta, prob_var)`: `prob` = per-individual crossover probability, `prob_var` = per-variable exchange probability.
   - **F5** the termination classes `MaximumFunctionCallTermination`, `TimeBasedTermination`, `TerminationCollection` are importable (paths in ALGORITHM_DESIGN §5.3) — or the callback fallback of §5.3 is needed and noted.
   - **F6** `get_reference_directions("das-dennis", 3, n_partitions=6)` returns 28 rows (and 84 rows for 4 objectives).
   - **F7** OR-Tools CP-SAT provides `AddMultiplicationEquality`, `AddHint`, solver parameters `max_time_in_seconds`, `random_seed`, `num_workers` (or `num_search_workers`), and the status values OPTIMAL, FEASIBLE, INFEASIBLE, MODEL_INVALID, UNKNOWN.
   Documentation team's sandbox check (pymoo 0.6.2, SciPy 1.18.1, OR-Tools 9.15): F1–F7 confirmed. This is **not** a substitute for the implementer's own check in the target environment.
   **If any fact is refuted, stop and file a Decision Request; do not improvise.**
6. Produce the Phase 0 report including AC-P0-5 (the decision statuses read from `DECISION_REGISTER.md`).
**Tasks (0B, after the gate):** create `configs/experiment.json` containing exactly the keys and the **approved** values of BENCHMARK_DESIGN §2 (plus `profiles.smoke` of §11); delete the `"experiment"` key from `instances.json`.
**Expected outputs:** the 0A files above and `docs/ENVIRONMENT_REPORT.md`; after 0B, `configs/experiment.json`.
**Tests:** none new; `pytest` collects without error.
**Completion criteria:** AC-P0-1…AC-P0-5 (AC-P0-3 second half only after 0B).

## Phase 1 — Errors, config loader, instances, golden fingerprints
**Decision gate (DECISION_REGISTER §5):** requires D20, D21 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/__init__.py`, `errors.py`, `config.py`, `instance/instance.py`, `instance/generator.py`, `instance/fingerprint.py`, `tests/golden/instance_fingerprints.json`, `tests/conftest.py`, `tests/unit/{test_config.py,test_instance.py,test_generator.py}`.
**Prerequisites:** Phase 0A for `errors.py` and `fingerprint.py`; the whole of Phase 0 (0A and 0B) for everything else in this phase.
**Tasks:**
1. **Before any refactoring**, run the *existing unchanged* generator for the 15 instances and write `tests/golden/instance_fingerprints.json` with the fingerprint function of BENCHMARK_DESIGN §4 (implement `fingerprint.py` first; it does not touch generator behaviour).
2. Implement `errors.py` (SA §7), `ExperimentConfig` + `load_experiment_config` (strict: unknown or missing keys → `ConfigError`; types per BENCHMARK_DESIGN §2; `config_hash()`).
3. Refactor `WAPInstance` per SA §4.1 (frozen, `eq=False`, `validate()`, read-only arrays, `regime`, `to_dict()` with fingerprint) and the generator per BENCHMARK_DESIGN §4 (identical RNG sequence; `InstanceGenerationError`; no `print`).
4. Implement fixtures `t0_instance` and `tiny_instances`.
**Expected outputs:** `errors.py`, `config.py` (`ExperimentConfig`, strict loader), refactored `instance/` package, `fingerprint.py`, `tests/golden/instance_fingerprints.json`, fixtures; tests U-01…U-09 green.
**Tests:** U-01…U-09.
**Completion criteria:** AC-P1-1…AC-P1-3 (all 15 fingerprints identical to the pre-refactor generator).

## Phase 2 — Model: objectives and feasibility
**Decision gate (DECISION_REGISTER §5):** requires D1, D2, D4 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/model/{objectives.py,feasibility.py}`, `tests/unit/{test_objectives.py,test_feasibility.py}`, `tests/regression/test_golden_values.py` (RG-01 part).
**Prerequisites:** Phase 1.
**Tasks:** implement `f1`, `f2` (ddof = 0), `f3` (aggregate), `f4` (dimensionless, λ from config), `evaluate`, `evaluate_batch` (vectorized over (P,n,m); must not allocate more than O(P·n·m) floats), `check_structure`, `is_feasible`, `feasibility_report` exactly as MM §4–5 and SA §6. Write the independent re-implementation used by tests.
**Expected outputs:** `model/objectives.py`, `model/feasibility.py`; test-local independent re-implementation; T0 table reproduced; tests U-10…U-19, U-23…U-25 and RG-01 green.
**Tests:** U-10…U-19, U-23…U-25, RG-01 (objective rows).
**Completion criteria:** AC-P2-1…AC-P2-3.

## Phase 3 — Pareto utilities and archive
**Decision gate (DECISION_REGISTER §5):** none — approval-independent.
**Files:** `benchzero/pareto/{dominance.py,archive.py}`, `tests/unit/{test_dominance.py,test_archive.py}`.
**Prerequisites:** Phase 0A and `errors.py` from Phase 1 (no other earlier phase).
**Tasks:** implement `dominates`, `non_dominated_mask` (algorithm of PARETO_METRICS §9, vectorized inner test), `non_dominated_set`, `union`, `dedupe`, `Archive`. Delete the old O(N²)-loop implementation only after the new tests pass.
**Expected outputs:** `pareto/dominance.py`, `pareto/archive.py`; old loop-based filter removed; tests green; measured timing of `non_dominated_mask` reported.
**Tests:** PM-15, PM-16, U-30…U-33 (PM-17, the T0 brute-force front, needs the objectives and is executed in Phase 6).
**Completion criteria:** AC-P3-1, AC-P3-2.

## Phase 4 — Solver interface, result types, registry
**Decision gate (DECISION_REGISTER §5):** requires D3, D21 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/{base.py,registry.py}`, `tests/solvers/test_contract.py` (framework with a dummy solver now; all 8 keys later).
**Prerequisites:** Phases 2 and 3.
**Tasks:** enums `Family`, `RunStatus`, `PointStatus`; `SolverResult` with derived properties; `RawSolve`; `SolverAdapter.run` template method (timers, `_solve` try/except → ERROR, structural check, rescoring, feasible mask); `SOLVER_KEYS`, `DISPLAY_NAMES`, `make_solver`; `guarantee_text(result)` helper returning exactly the templates of RESEARCH_SPECIFICATION §5.1; the pure status-derivation function implementing the precedence rule of SYSTEM_ARCHITECTURE §4.2. Provide a test-only `DummySolver`.
**Expected outputs:** `solvers/base.py` (enums, `SolverResult`, `RawSolve`, `SolverAdapter`), `solvers/registry.py`, `guarantee_text`, status-derivation function, `DummySolver` for tests; tests green.
**Tests:** SV-01…SV-05, SV-08, SV-09, SV-63 and SV-64 against `DummySolver`/mocks.
**Completion criteria:** AC-P4-1, AC-P4-2.

## Phase 5 — Heuristics
**Decision gate (DECISION_REGISTER §5):** requires D16, D21 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/heuristics/{greedy_cost.py,list_balance.py}`, `tests/solvers/test_heuristics.py`.
**Prerequisites:** Phase 4.
**Tasks:** implement ALGORITHM_DESIGN §3–4 exactly (ordering, tie-breaks, under-staffing metadata). Register both keys.
**Expected outputs:** `heuristics/greedy_cost.py`, `heuristics/list_balance.py`, both registered; per-instance outcome table of both heuristics on the 15 instances in the phase report (informational).
**Tests:** SV-10…SV-14, contract tests SV-01…SV-07 for both keys.
**Completion criteria:** AC-P5-1.

## Phase 6 — Metrics
**Decision gate (DECISION_REGISTER §5):** requires D4, D7, D9, D21 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/metrics/{reference_front.py,normalization.py,hypervolume.py,igd_plus.py,epsilon_indicator.py,spread.py,compute.py}`, `tests/unit/{test_metrics.py,test_normalizer.py}`.
**Prerequisites:** Phase 3 (no solver dependency).
**Tasks:** implement PARETO_METRICS §2–8 exactly; implement `RunSummary` and the **pure** function `compute_metrics_table(summaries, cfg, solver_subset=None)` (SYSTEM_ARCHITECTURE §3, §6) that builds the reference front per instance, normalizes, computes the four indicators for every summary and returns the `metrics.csv` table of BENCHMARK_DESIGN §9 (including `metrics_by_instance_solver` aggregation via a second pure function `aggregate_by_instance_solver(df)`). No file access in `metrics/`. Tests build `RunSummary` objects by hand.
**Expected outputs:** `metrics/` modules, `RunSummary`, pure `compute_metrics_table` and `aggregate_by_instance_solver`; tests PM-1…PM-19 green.
**Tests:** PM-1…PM-19.
**Completion criteria:** AC-P6-1, AC-P6-2.

## Phase 7 — Metaheuristic core and NSGA-II
**Decision gate (DECISION_REGISTER §5):** requires D2, D4, D6, D10, D13, D16 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/meta/{common.py,nsga2.py}`, `tests/solvers/{test_operators.py,test_budgets.py,test_meta_invariants.py}` (NSGA-II parts).
**Prerequisites:** Phases 4 and 6.
**Tasks:** `WAPProblem`, `decode_population` (ALGORITHM_DESIGN §1.1), operator factory (§1.5, with the `prob_var` fix), `ArchiveCallback`, termination (§5.3), `NSGA2Solver`. Resolve the pymoo API details recorded in Phase 0.
**Expected outputs:** `meta/common.py` (`WAPProblem`, decode/repair, operator factory, `ArchiveCallback`, termination helper), `meta/nsga2.py`; operator tests incl. the negative control; timing of an E = 2,000 run on L5 in the report.
**Tests:** SV-20…SV-24, SV-30, SV-34, SV-35, SV-40…SV-44 for `nsga2`, contract tests.
**Completion criteria:** AC-P7-1…AC-P7-3.

## Phase 8 — NSGA-III, MOEA/D, SA-GA
**Decision gate (DECISION_REGISTER §5):** requires D2, D4, D6, D10, D13, D16 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/meta/{nsga3.py,moead.py,saga.py}`, `RunningNormalizer` in `meta/common.py`, test extensions.
**Prerequisites:** Phase 7.
**Tasks:** implement ALGORITHM_DESIGN §5.4–5.6 exactly, sharing decode/operators/archive; MOEA/D and SA-GA use `better()` feasibility-first logic and `RunningNormalizer`.
**Expected outputs:** `meta/nsga3.py`, `meta/moead.py`, `meta/saga.py`, `RunningNormalizer`; budget and invariant tests green for all four metaheuristics.
**Tests:** SV-24, SV-31…SV-34, SV-40…SV-44 for the three keys; contract tests.
**Completion criteria:** AC-P8-1, AC-P8-2.

## Phase 9 — MILP + augmented ε-constraint
**Decision gate (DECISION_REGISTER §5):** requires D1, D3, D4, D5, D17, D18 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/exact/milp_eps.py`, `tests/solvers/test_exact_milp.py`, `tests/solvers/test_status_mapping.py` (SV-60 and the MILP part of SV-62).
**Prerequisites:** Phases 2, 4.
**Tasks:** sparse model builder (MM §8.1, ALGORITHM_DESIGN §6.1), payoff table, grid, sweep with roll-forward budget, status mapping, per-point records, claims metadata (`model = "milp_mad_proxy"`).
**Expected outputs:** `exact/milp_eps.py` with per-point records and claims metadata; tests SV-50…SV-53, SV-60, SV-62 (MILP), SV-70…SV-75 green; status counts of the M1 run in the report.
**Tests:** SV-50…SV-53, SV-60, SV-62 (MILP part), SV-70…SV-75 for this key, contract tests, SV-36 (MILP).
**Completion criteria:** AC-P9-1…AC-P9-3.

## Phase 10 — CP model with lexicographic ordering
**Decision gate (DECISION_REGISTER §5):** requires D1, D3, D4, D5, D17 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/solvers/exact/{quantize.py,cp_lex.py}`, `tests/unit/test_quantize.py`, `tests/solvers/test_exact_cp.py`.
**Prerequisites:** Phases 2, 4.
**Tasks:** quantization (MM §8.2; metadata of rounding errors); CP model builder; 6 orderings × 3 stages with roll-forward budget; hint reuse; status mapping; overflow guard.
**Expected outputs:** `exact/quantize.py`, `exact/cp_lex.py` with per-stage records; tests U-20…U-22, SV-54…SV-58, SV-61, SV-62 (CP) green; status counts of the M1 run in the report.
**Tests:** U-20…U-22, SV-54…SV-58, SV-61, SV-62 (CP part), SV-70…SV-75, contract tests, SV-36 (CP).
**Completion criteria:** AC-P10-1…AC-P10-3.

## Phase 11 — Benchmark runner, storage, manifest, logging, CLI
**Decision gate (DECISION_REGISTER §5):** requires D5, D6, D14, D18, D21 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/benchmark/{jobs.py,runner.py,storage.py,manifest.py,logging_setup.py}`, `benchzero/cli.py`, `benchzero/__main__.py`, tests under `tests/integration/`.
**Prerequisites:** Phases 5, 6, 8, 9, 10.
**Tasks:** job list, shuffle, NOT_RUN records, multiprocessing runner with environment variables set before numpy import, `execute_job` exception wrapper, atomic storage, `load_summaries`, resume, manifest (REPRODUCIBILITY §3), JSON-lines logging, CLI commands `generate`, `run`, `metrics` (the `metrics` command calls `storage.load_summaries` then `compute_metrics_table`; BENCHMARK_DESIGN §8–9), exit codes (SA §8).
**Expected outputs:** `benchmark/` modules, `cli.py` (`generate`, `run`, `metrics`), `integrity.json` writer, manifest, JSON-lines log; `run --dry-run` table listing 240 records; integration tests green.
**Tests:** IN-02…IN-08, IN-10, all SV contract tests for all 8 keys.
**Completion criteria:** AC-P11-1…AC-P11-4.

## Phase 12 — Statistics
**Decision gate (DECISION_REGISTER §5):** requires D4, D12, D19 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/stats/{ranking.py,friedman.py,nemenyi.py,analysis.py}`, `tests/unit/{test_ranking.py,test_friedman.py,test_nemenyi.py}`.
**Prerequisites:** Phase 6.
**Tasks:** STATISTICAL_ANALYSIS §2–8 including the invariants, sensitivity analyses S1–S3, supplementary tests, improvement and runtime-variability files, `stats_summary.json`. CLI command `stats`.
**Expected outputs:** `stats/` modules; all files of STATISTICAL_ANALYSIS §8 produced from a synthetic metrics table; ST tests green.
**Tests:** ST-1…ST-13.
**Completion criteria:** AC-P12-1, AC-P12-2.

## Phase 13 — Reporting
**Decision gate (DECISION_REGISTER §5):** requires D3, D19 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** `benchzero/reporting/{tables.py,figures.py,report.py}`, `tests/integration/test_report.py`.
**Prerequisites:** Phases 11, 12.
**Tasks:** tables (Markdown + CSV + LaTeX): solver portfolio with guarantee/model column, per-regime HV/IGD⁺/ε⁺/spread/runtime/feasibility, exact status counts, mean ranks, Nemenyi pairwise, sensitivity results; figures (matplotlib, PNG + PDF): runtime vs n (log–log, solvers present), HV vs runtime per regime, f1–f2 / f1–f3 / f2–f3 projections of reference front and selected fronts, CD diagram; `report/README_numbers.md` documenting `stats_summary.json`; smoke stamp rule; CLI commands `report`, `verify` (REPRODUCIBILITY §8), `all`.
**Expected outputs:** `reporting/` modules; all tables and figures of BENCHMARK_DESIGN §13; `report/README_numbers.md`; CLI `report`, `verify`, `all`.
**Tests:** IN-01 (partial), IN-09.
**Completion criteria:** AC-P13-1, AC-P13-2.

## Phase 14 — Smoke run and system acceptance
**Decision gate (DECISION_REGISTER §5):** requires all decisions of Phases 2–13 APPROVED before this phase (or the gated part of it) may start; otherwise stop and file a Decision Request.
**Files:** none new except fixes.
**Prerequisites:** Phase 13.
**Tasks:** run `python -m benchzero all --smoke`; run the complete test suite with coverage; run the architecture/hygiene tests; execute the validity gates (ACCEPTANCE_CRITERIA §4) and the consistency checklist (§5); produce the final progress report with the exact test counts.
**Expected outputs:** A smoke run directory with all artefacts; coverage report; completed ACCEPTANCE_CRITERIA §4 and §5 checklists; final Phase 14 report with exact test counts.
**Tests:** whole suite, IN-01.
**Completion criteria:** AC-G-1…AC-G-8.

## Phase 15 — Official experiment and hand-off
**Decision gate (DECISION_REGISTER §5):** **all** of D1–D21 resolved (APPROVED or PAPER-DERIVED) **and** the author's written approval of the Phase 14 report.
**Files to create/modify:** none under `benchzero/`; creates `results/<official_run>/` (all artefacts of BENCHMARK_DESIGN §12) and `reports/phase-15.md`.
**Prerequisites:** Phase 14 complete; clean git commit (`git_dirty = false`); official `configs/experiment.json` committed with the approved values; `requirements.lock` environment active.
**Tasks:**
1. Confirm the gate (print the statuses read from `DECISION_REGISTER.md` in the report).
2. `python -m benchzero generate` — fingerprints equal the golden file.
3. `python -m benchzero run --config configs/experiment.json --out results/<name>` (up to ≈ 50 h sequential worst case, BENCHMARK_DESIGN §5).
4. `python -m benchzero metrics|stats|report --run-dir results/<name>`; then `verify`.
5. Deliver the run directory and `reports/phase-15.md`; **do not edit the paper** — the author updates `BenchZero.docx` from `stats_summary.json`.
**Expected outputs:** official run directory with 240 records, manifest, `integrity.json`, `metrics*.csv`, `stats/*` (including sensitivity analyses if D19 approved), `report/*`; successful `verify`.
**Tests:** `python -m benchzero verify --run-dir …` exits 0; full test suite re-run on the same commit (counts recorded).
**Completion criteria:** AC-G-9…AC-G-13.
