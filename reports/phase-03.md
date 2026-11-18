# Phase 03 — Pareto Utilities and Archive

## Pre-phase checklist (§6)
```
Phase 3 gate (DECISION_REGISTER §5): none — approval-independent (dimension-agnostic)
Statuses read from DECISION_REGISTER.md today:
  D8  = PAPER-DERIVED
  D15 = PAPER-DERIVED
Result: GO (approval-independent)
Paper-derived items used: Pareto dominance definition, non-dominated set, union
Pending items NOT implemented: none for this phase
```

## Status
Done

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P3-1:** Met. PM-15, PM-16, U-30…U-33 pass.
  - U-30 (`dominates`): passed (7 test cases).
  - U-31, PM-15 (`non_dominated_mask` vs O(N²) reference over 200 random sets with ties and duplicates): passed.
  - PM-16 (`unique=True` deduplication): passed.
  - U-32 (`non_dominated_set`, `union`): passed (5 test cases).
  - U-33 (`dedupe`): passed (5 test cases).
  - Archive unit tests: passed (12 test cases).
- **AC-P3-2:** Met. `non_dominated_mask` on 5,000 random 3-D points measured at **0.052 s** (threshold < 2.0 s).

## Files created/changed
- `benchzero/pareto/__init__.py` (created)
- `benchzero/pareto/dominance.py` (created: `dominates`, `non_dominated_mask`, `non_dominated_set`, `union`, `dedupe`)
- `benchzero/pareto/archive.py` (created: `Archive` with payload tracking and non-domination maintenance)
- `benchzero/instance/pareto.py` (delegated `non_dominated_filter` and `dominates` to new implementation; removed O(N²) loops)
- `tests/test_dominance.py` (created: 28 test cases including 200-trial randomized property testing)
- `tests/test_archive.py` (created: 12 test cases)

## Commands run and results
- `python -m pytest tests/test_dominance.py tests/test_archive.py -v`: 40 passed in 0.58s
- `python -m pytest tests/test_dominance.py -k test_performance_5000_points -s`:
  `non_dominated_mask(5000, 3): 0.052s, front size = 45` — PASSED
- `python -m pytest tests/ -v`: 72 passed in 1.10s

## Deviations from the specification
None.

## Unresolved issues / risks
None.

## Decision Requests filed
None.

## Next phase gate satisfied
- Phase 2: NO (blocked by D2, D4)
- Phase 4: NO (blocked by D3, D21)
- Phase 6: NO (blocked by D4, D7, D9, D21)
All subsequent phases require author approval of pending decisions.

