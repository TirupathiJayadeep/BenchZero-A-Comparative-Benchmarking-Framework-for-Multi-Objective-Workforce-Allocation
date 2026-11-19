# Phase 02 — Model: Objectives and Feasibility

## Pre-phase checklist (§6)
```
Phase 2 gate (DECISION_REGISTER §5): D1, D2, D4, D15
Statuses read from DECISION_REGISTER.md today:
  D1  = APPROVED WITH CHANGES (2026-11-16)
  D2  = APPROVED (2026-11-18)
  D4  = APPROVED (2026-11-18)
  D15 = PAPER-DERIVED
Result: GO (all gate decisions approved)
Paper-derived items used: f1 linear cost, f2 population std (D15), C1-C4 constraints
Pending items NOT implemented: none
```

## Status
Done

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P2-1:** Met. U-10…U-19, U-23…U-25 and RG-01 (objective rows) pass.
  - U-10 (T0 table reproduced): passed within 1e-6.
  - U-11 (`evaluate_batch` == row-wise `evaluate`): passed within 1e-12.
  - U-12 (Independent re-implementation agrees on 500 random matrices): passed within 1e-9.
  - U-13 (Lemma 1: f4 <= 1e-9 iff C1/C3 hold across 6,000 evaluations): passed (0 mismatches).
  - U-14 (λ affects only overflow term): passed within 1e-12.
  - U-15 (Structural errors raise `StructuralViolationError`): passed.
  - U-16 (f2 uses ddof=0): passed.
  - U-17 (f3 monotonicity): passed.
  - U-18 (Feasibility tolerance 1e-9): passed.
  - U-19 (`feasibility_report` diagnostics): passed.
  - U-23 (Non-compensation between skills): passed.
  - U-24 (Additive capacities without surplus credit): passed.
  - U-25 (Skills are capacities > 1 accepted): passed.
- **AC-P2-2:** Met. Test-local independent re-implementation agrees with `model.objectives`.
- **AC-P2-3:** Met. `evaluate_batch` on 100 random matrices of instance L5 ($500 \times 40$) measured at **0.038 s** (threshold $< 5.0$ s).

## Files created/changed
- `benchzero/model/__init__.py` (created)
- `benchzero/model/feasibility.py` (created: `check_structure`, `f4_components`, `is_feasible`, `feasibility_report`)
- `benchzero/model/objectives.py` (created: `f1_total_cost`, `f2_workload_imbalance`, `f3_skill_mismatch`, `f4_constraint_violation`, `evaluate`, `evaluate_batch`)
- `benchzero/instance/objectives.py` (delegated to `model/objectives.py` and `model/feasibility.py`)
- `tests/test_objectives.py` (rewritten: comprehensive U-10, U-11, U-12, U-16, U-17, U-23, U-24, AC-P2-3 test suite)
- `tests/test_feasibility.py` (created: U-13, U-14, U-15, U-18, U-19 test suite)
- `tests/test_bruteforce_front.py` (updated to respect C2 structural constraints)

## Commands run and results
- `python -m pytest tests/test_objectives.py tests/test_feasibility.py -v`: 14 passed in 0.65s
- `python -m pytest tests/ -v`: 95 passed in 9.83s

## Deviations from the specification
None.

## Unresolved issues / risks
None.

## Next phase gate satisfied
- Phase 4 gate (D3, D21): YES (both approved).
- Phase 5 gate (D16, D21): YES (both approved).
- Phase 6 gate (D4, D7, D9, D21): YES (all approved).

