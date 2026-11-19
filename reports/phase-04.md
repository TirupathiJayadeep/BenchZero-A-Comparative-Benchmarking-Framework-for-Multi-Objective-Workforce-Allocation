# Phase 04 — Solver Interface, Result Types, Registry

## Pre-phase checklist (§6)
```
Phase 4 gate (DECISION_REGISTER §5): D3, D21
Statuses read from DECISION_REGISTER.md today:
  D3  = APPROVED (2026-11-18)
  D21 = APPROVED (2026-11-18)
Result: GO (all gate decisions approved)
Paper-derived items used: uniform adapter contract, 8 solvers of Table 2
Pending items NOT implemented: none
```

## Status
Done

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P4-1:** Met. SV-01…SV-05, SV-08, SV-09, SV-63, SV-64 pass with DummySolver and mocks.
- **AC-P4-2:** Met. `SOLVER_KEYS` equals the eight keys in that exact canonical order (`milp_eps`, `cp_lex`, `greedy_cost`, `list_balance`, `nsga2`, `nsga3`, `moead`, `saga`).

## Files created/changed
- `benchzero/solvers/base.py` (rewritten: `Family`, `RunStatus`, `PointStatus`, `derive_run_status`, `RawSolve`, `SolverResult`, `guarantee_text`, `SolverAdapter.run`)
- `benchzero/solvers/registry.py` (created: `SOLVER_KEYS`, `DISPLAY_NAMES`, `make_solver`, `register_solver`)
- `tests/test_contract.py` (created: 7 comprehensive test suites covering SV-01..SV-05, SV-08, SV-09, SV-63, SV-64, AC-P4-2)

## Commands run and results
- `python -m pytest tests/test_contract.py -v`: 7 passed in 1.11s

## Deviations from the specification
None.

## Unresolved issues / risks
None.

## Next phase gate satisfied
Phase 5 gate (D16, D21): YES (both approved).

