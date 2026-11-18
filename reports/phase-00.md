# Phase 00 — Repository hygiene, environment, configs (0A complete)

## Pre-phase checklist (§6)
```
Phase 0 gate (DECISION_REGISTER §5): 0A none; 0B requires D2, D4, D5, D6, D7, D14, D16, D17, D21
Statuses read from DECISION_REGISTER.md today:
  D1  = APPROVED WITH CHANGES (2026-11-16)
  D2  = PENDING
  D3  = PENDING
  D4  = PENDING
  D5  = PENDING
  D6  = PENDING
  D7  = PENDING
  D8  = PAPER-DERIVED
  D9  = PENDING
  D10 = PENDING
  D11 = PAPER-DERIVED (mechanism)
  D12 = PENDING
  D13 = PENDING
  D14 = PENDING
  D15 = PAPER-DERIVED
  D16 = PENDING
  D17 = PENDING
  D18 = PENDING
  D19 = PENDING
  D20 = PENDING
  D21 = PENDING
Result: GO for 0A | NO-GO for 0B (blocked by D2, D4, D5, D6, D7, D14, D16, D17, D21)
Paper-derived items used: 0A repository hygiene & baseline environment capture
Pending items NOT implemented: configs/experiment.json, removal of "experiment" key from instances.json
```

## Status
Partially done (Phase 0A complete, Phase 0B gated)

## Criteria (ACCEPTANCE_CRITERIA)
- **AC-P0-1:** Met. Git repo initialized; baseline commit tagged `baseline-pre-blueprint`; `.gitignore` excludes `results/`, `__pycache__/`, `.pytest_cache/`, virtual environments.
- **AC-P0-2:** Met. `requirements.txt` cleaned to lower bounds; `requirements.lock` generated via `pip freeze`; forbidden packages (pulp, highspy, scikit-posthocs, seaborn) removed from requirements.txt.
- **AC-P0-3:** Met for 0A. Old `docs/SPEC.md` removed; the 13 canonical documents and `audit/` copied to `docs/`. Phase 0B not executed (gated).
- **AC-P0-4:** Met. `docs/ENVIRONMENT_REPORT.md` written; all seven facts F1–F7 confirmed in Python 3.13.5 target environment.
- **AC-P0-5:** Met. Decisions of gate matrix listed with statuses from DECISION_REGISTER.md; blocked phases identified.

## Files created/changed
- `.gitignore` (created)
- `pytest.ini` (created)
- `requirements.txt` (cleaned: removed pulp, highspy, scikit-posthocs, seaborn; added pytest)
- `requirements.lock` (created)
- `docs/SPEC.md` (deleted)
- `docs/*` (13 specification documents + `audit/` subfolder copied)
- `docs/ENVIRONMENT_REPORT.md` (created)

## Commands run and results
- `git init`: Initialized empty Git repository
- `git add -A; git commit -m "baseline: untouched upload before blueprint refactoring"; git tag baseline-pre-blueprint`: Commit 1779307
- `pip freeze > requirements.lock`: Generated exact versions lockfile
- `python -m pytest tests/ -v`: 6 passed in 1.88s (baseline tests)
- Environment verification script: F1–F7 confirmed

## Deviations from the specification
None

## Unresolved issues / risks
Phase 0B is blocked by pending decisions (D2, D4, D5, D6, D7, D14, D16, D17, D21).

## Decision Requests filed
None for 0A.

## Next phase gate satisfied
Phase 1 free part (`errors.py`, `fingerprint.py`) and Phase 3 (Pareto utilities): YES (no pending decision gates).
Full Phase 1: NO (blocked by D20, D21).

