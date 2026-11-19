# Phase 01 — Errors, Config Loader, Instances, Golden Fingerprints

## Pre-phase checklist (§6)
```
Phase 1 gate (DECISION_REGISTER §5): D20, D21
Statuses read from DECISION_REGISTER.md today:
  D20 = APPROVED (2026-11-18)
  D21 = APPROVED (2026-11-18)
Result: GO (all gate decisions approved)
Paper-derived items used: 15 instances across 3 regimes, generator RNG sequence
Pending items NOT implemented: none
```

## Status
Done

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P1-1:** Met. U-01…U-09 pass.
  - U-01 (`validate()` accepts all 15 instances): passed.
  - U-02 (`validate()` rejects invalid inputs): passed.
  - U-03 (Arrays are read-only): passed.
  - U-04 (Golden fingerprints match): passed.
  - U-05 (Generator determinism): passed.
  - U-06 (Regime property): passed.
  - U-07 (Generator failure raises `InstanceGenerationError`): passed.
  - U-08 (Instance equality is identity-based): passed.
  - U-09 (Config loader strict validation): passed.
- **AC-P1-2:** Met. Golden fingerprints file committed before generator refactoring; all 15 fingerprints identical to pre-refactor generator.
- **AC-P1-3:** Met. No `print` and no bare `RuntimeError` in `instance/`; `InstanceGenerationError` raised on failure.

## Files created/changed
- `benchzero/config.py` (rewritten: immutable `ExperimentConfig`, strict `load_experiment_config`, `config_hash`)
- `benchzero/instance/instance.py` (rewritten: `WAPInstance(frozen=True, eq=False)`, shape & positivity & availability validation, read-only arrays, `regime`, `to_dict`)
- `benchzero/instance/generator.py` (refactored: identical RNG sequence, `InstanceGenerationError`, no prints)
- `configs/experiment.json` (created: complete parameter registry + smoke profile)
- `configs/instances.json` (cleaned: removed `"experiment"` key)
- `tests/conftest.py` (created: `t0_instance`, `tiny_instances`, `default_cfg`, `cfg_fast`)
- `tests/test_config.py` (created: U-09 test suite)
- `tests/test_instance.py` (created: U-01, U-02, U-03, U-06, U-08, U-25 test suite)
- `tests/test_generator.py` (updated: U-04, U-05, U-07 test suite)

## Commands run and results
- `python -m pytest tests/test_config.py tests/test_instance.py tests/test_generator.py -v`: 18 passed in 0.95s

## Deviations from the specification
None.

## Unresolved issues / risks
None.

## Next phase gate satisfied
Phase 2 gate (D1, D2, D4): YES (all approved).

