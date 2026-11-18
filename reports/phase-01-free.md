# Phase 01 (Free Part) — Errors, Instance Fingerprinting & Golden Hashes

## Pre-phase checklist (§6)
```
Phase 1 gate (DECISION_REGISTER §5): Full Phase 1 requires D20, D21
Free part: errors.py and fingerprint.py (approval-independent per ROADMAP §Phase 1)
Statuses read from DECISION_REGISTER.md today:
  D20 = PENDING
  D21 = PENDING
Result: GO for free part (errors.py, fingerprint.py, golden hashes) | NO-GO for generator/instance refactor
Paper-derived items used: SHA-256 canonical byte order fingerprinting
Pending items NOT implemented: WAPInstance refactoring (SA §4.1), generator refactoring (InstanceGenerationError, no print)
```

## Status
Partially done (free components implemented and tested; full generator refactor awaiting D20/D21)

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P1-2 (partial):** Met. `tests/golden/instance_fingerprints.json` generated and committed using untouched generator prior to any generator refactoring.
- **Errors hierarchy:** Met. All 9 error classes inherit from `BenchZeroError`.

## Files created/changed
- `benchzero/errors.py` (created: exception hierarchy)
- `benchzero/instance/fingerprint.py` (created: `instance_fingerprint` with SHA-256 canonical hashing)
- `tests/golden/instance_fingerprints.json` (created: 15 golden instance fingerprints)
- `tests/test_errors.py` (created: 20 unit tests)
- `tests/test_fingerprint.py` (created: 6 unit tests)

## Commands run and results
- `python -m pytest tests/test_errors.py tests/test_fingerprint.py -v`: 26 passed in 0.52s

## Deviations from the specification
None

## Unresolved issues / risks
Generator refactoring and strict ExperimentConfig loader remain blocked by D20 and D21.

## Decision Requests filed
None.

## Next phase gate satisfied
Phase 3 gate satisfied (approval-independent).

