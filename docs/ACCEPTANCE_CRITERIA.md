# ACCEPTANCE_CRITERIA.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Measurable pass/fail conditions. A phase is **done** only when every listed criterion is met and demonstrated in the progress report with the actual command output. Test IDs → `TESTING_STRATEGY.md`; parameters → `BENCHMARK_DESIGN.md` §2; formulas → `MATHEMATICAL_MODEL.md`.

**Decision gate:** a criterion that depends on a pending decision (`DECISION_REGISTER.md` §5, `TESTING_STRATEGY.md` §11) cannot be evaluated, and its phase cannot start, until that decision is APPROVED.

Status vocabulary in reports: **Met / Not met / Not executed / Blocked by environment** (reason required for the last two). "Not executed" or "Blocked" never counts as Met.

---

## 1. Phase criteria

| ID | Criterion |
|---|---|
| AC-P0-1 | Git repository exists; baseline commit tagged `baseline-pre-blueprint`; `.gitignore` excludes `results/`, `__pycache__/`, `.pytest_cache/`, virtual environments |
| AC-P0-2 | `requirements.txt` (lower bounds) and `requirements.lock` (exact versions) exist; `pip check` reports no broken requirements; none of the forbidden packages of test AR-02 is listed |
| AC-P0-3 | **Phase 0A:** old `docs/SPEC.md` removed; the 12 specification documents, `DECISION_REGISTER.md` and `audit/` are in `docs/`. **Phase 0B (only after its gate, DECISION_REGISTER §5):** `configs/experiment.json` contains every key and the **approved** value of BENCHMARK_DESIGN §2 (script output pasted in the report) and `instances.json` has no `"experiment"` key |
| AC-P0-4 | The environment report lists installed versions and states, for each of the seven facts F1–F7 of Roadmap Phase 0 task 6, "confirmed" or "refuted"; any "refuted" stops the project until the author decides |
| AC-P0-5 | The Phase 0 report lists, for every later phase, the decisions of the gate matrix with their statuses **as read from `DECISION_REGISTER.md` on that day** (at this version D1 is APPROVED WITH CHANGES; the others are PENDING or PAPER-DERIVED) and states which phases are therefore blocked |
| AC-P1-1 | U-01…U-09 pass |
| AC-P1-2 | The golden fingerprint file was committed **before** the first change to `generator.py` (git history shows it) and U-04 passes |
| AC-P1-3 | No `print` and no bare `RuntimeError` in `instance/`; `InstanceGenerationError` raised on failure (U-07) |
| AC-P2-1 | U-10…U-19, U-23…U-25 and RG-01 (objective rows) pass |
| AC-P2-2 | The test-local independent re-implementation agrees with `model.objectives` (U-12) |
| AC-P2-3 | `evaluate_batch` on 100 random matrices of instance L5 (500×40): the measured time is reported; provisional threshold < 5 s (not calibrated; a miss is reported to the author, never silently loosened) |
| AC-P3-1 | PM-15, PM-16, U-30…U-33 pass (PM-17 is checked in Phase 6, AC-P6-1) |
| AC-P3-2 | `non_dominated_mask` on 5,000 random 3-D points: the measured time is reported; provisional threshold < 2 s (not calibrated; a miss is reported, never silently loosened) |
| AC-P4-1 | SV-01…SV-05, SV-08, SV-09, SV-63, SV-64 pass with the dummy solver and mocks |
| AC-P4-2 | `SOLVER_KEYS` equals the eight keys of RESEARCH_SPECIFICATION §3 in that order (RG-03) |
| AC-P5-1 | SV-10…SV-14 and contract tests pass for `greedy_cost`, `list_balance`; both run on all 15 instances without exception (the per-instance feasibility outcome is reported, no threshold) |
| AC-P6-1 | PM-1…PM-19 pass |
| AC-P6-2 | `metrics/` imports only the packages allowed by SYSTEM_ARCHITECTURE §3 (AR-01 restricted to this package) and performs no file access |
| AC-P7-1 | SV-20…SV-24 pass, including the negative control SV-21 |
| AC-P7-2 | SV-30, SV-34, SV-35, SV-40…SV-44 pass for `nsga2` |
| AC-P7-3 | `nsga2` with E = 2,000 on L5 completes without exception; wall-clock and archive size reported |
| AC-P8-1 | SV-31…SV-33, SV-40…SV-44 pass for `nsga3`, `moead`, `saga` |
| AC-P8-2 | SV-24 and the contract tests pass for all four metaheuristics; all four use the same operator factory (code inspection noted in report) |
| AC-P9-1 | SV-50…SV-53, SV-60, SV-62 (MILP) pass |
| AC-P9-2 | SV-70…SV-75 pass for `milp_eps` |
| AC-P9-3 | `milp_eps` on M1 with `exact_budget_seconds = 120` finishes within budget + 10 s with valid statuses and no exception (marker `slow`); status counts reported |
| AC-P10-1 | U-20…U-22 and SV-54…SV-58 pass |
| AC-P10-2 | SV-61, SV-62 (CP), SV-70…SV-75 pass for `cp_lex` |
| AC-P10-3 | `cp_lex` on M1 with budget 120 s finishes within budget + 10 s with valid statuses and no exception; status counts reported |
| AC-P11-1 | IN-02…IN-08, IN-10 pass |
| AC-P11-2 | Contract tests SV-01…SV-07 pass for **all eight** keys |
| AC-P11-3 | `python -m benchzero generate` prints 15 fingerprints equal to the golden file |
| AC-P11-4 | `python -m benchzero run --config configs/experiment.json --dry-run` lists exactly 240 records: 230 executable + 10 NOT_RUN, with the per-solver counts of BENCHMARK_DESIGN §5 |
| AC-P12-1 | ST-1…ST-13 pass |
| AC-P12-2 | `stats` on a synthetic metrics table writes every file of STATISTICAL_ANALYSIS §8 |
| AC-P13-1 | IN-09 passes; `report` on smoke data writes every table and figure named in Roadmap Phase 13 |
| AC-P13-2 | Smoke stamp present on every artefact; `paper_tables/` absent for smoke runs |
| AC-P13-3 | `python -m benchzero verify --run-dir <smoke run>` exits 0; after manually altering one byte of a raw file it exits 4 (IN-11) |

## 2. Global criteria (Phase 14)

| ID | Criterion |
|---|---|
| AC-G-1 | Full suite: **0 failed, 0 skipped, 0 xfail**; coverage ≥ 85 % overall and ≥ 95 % in `model/`, `pareto/`, `metrics/`, `stats/` |
| AC-G-2 | IN-01 (smoke pipeline) passes with exit code 0 |
| AC-G-3 | AR-01…AR-06 pass |
| AC-G-4 | The scientific-validity gates of §4 and the consistency checklist of §5 are completed, every item with evidence |
| AC-G-5 | Smoke run contains zero ERROR records and every record of every one of the 8 solvers has a valid status |
| AC-G-6 | Determinism: two smoke runs produce identical raw `F` arrays for every record whose status is not TIME_LIMIT; `metrics.csv` (without the `runtime_*` columns) is identical for every instance on which **no** run has status TIME_LIMIT (reference fronts, hence normalized indicators, depend on every run of the instance) |
| AC-G-7 | Every solver's result in the smoke run passes the rescoring check (SV-03) |
| AC-G-8 | No file in `benchzero/` contains `TODO`, `FIXME`, `XXX`, or hard-coded numbers from the paper's tables |

## 3. Official-run criteria (Phase 15)

| ID | Criterion |
|---|---|
| AC-G-9 | 240 records, zero ERROR, every instance has a non-empty reference front, every executed run has the correct status vocabulary |
| AC-G-10 | `stats_summary.json` exists; rank invariants hold; Friedman agrees with SciPy to 1e-9; S1, S2, S3 outputs exist |
| AC-G-11 | `report/README_numbers.md` maps every reported number to a key of `stats_summary.json` or a metrics column; no hand-typed result anywhere |
| AC-G-12 | The author has reviewed the Phase 14 and Phase 15 reports and approved the hand-off in writing |
| AC-G-13 | **No unapproved methodology was implemented:** for every commit touching code governed by decision Dn, the Approval Record shows Dn APPROVED on a date not later than the commit date (checked from `git log` against `DECISION_REGISTER.md` §6); the report lists this check |

## 4. Scientific-validity gates (checked in Phase 14 and again in Phase 15)

| # | Gate | Evidence required |
|---|---|---|
| V1 | f3 and f4 are implemented exactly as **approved** in D1/D2 (MM §5.3–5.4 in the approved wording) | U-10, U-13, grep shows no other definition |
| V2 | Infeasible solutions never enter a front, reference front or indicator | PM-18, SV-40, metrics code inspection |
| V3 | Exact-solver outputs are rescored on true f1, f2, f3; the report's solver table names the model (`milp_mad_proxy`, `cp_true_std_quantized`) and the guarantee wording of RESEARCH_SPECIFICATION §5 | SV-53, `guarantee_text` test, report table |
| V4 | No sentence generated by the software says "optimal" without "for model …" | SV-63, grep of report output |
| V5 | Equal evaluation budget for the four metaheuristics | SV-30…SV-33, config |
| V6 | Mean-rank table passes the invariants | ST-9, runtime assertion |
| V7 | `NOT_RUN` exact entries are visibly marked as imputed worst ranks, and S1/S2 are reported | report table footnotes |
| V8 | Every number in report/tables derives from stored runs; no constants copied from the paper | AC-G-8, AC-G-11 |
| V9 | `milp_eps` and `cp_lex` thread/determinism caveats appear in the manifest and report | manifest keys, report footnote |

## 5. Consistency checklist (cross-document; ticked by the implementer before Phase 14 closes)

- [ ] Every parameter value in `configs/experiment.json` equals the registry of BENCHMARK_DESIGN §2.
- [ ] The eight solver keys, display names and families equal RESEARCH_SPECIFICATION §3 everywhere (code, tables, figures).
- [ ] f1–f4 formulas in code equal MATHEMATICAL_MODEL §5; the T0 table (§11) is reproduced by `evaluate`.
- [ ] Indicator code equals PARETO_METRICS (normalization, reference point 1.1, empty-set rules).
- [ ] Statistical code equals STATISTICAL_ANALYSIS (tie-corrected Friedman, CD formula, invariants).
- [ ] Budgets: metaheuristics stop at `meta_max_evaluations` or `meta_budget_seconds`; exact solvers use the shared roll-forward budget.
- [ ] Heuristics return a single flagged-infeasible solution when under-staffed; no silent repair.
- [ ] The experiment contains 15 instances, 3 seeds for stochastic solvers, exact solvers only on S/M instances.
- [ ] No hidden global state beyond the documented reseeding of NumPy's global RNG inside metaheuristic runs (ALGORITHM_DESIGN §1.5a); all outputs are files under the run directory.
- [ ] No module outside `benchzero/cli.py` prints to stdout.
