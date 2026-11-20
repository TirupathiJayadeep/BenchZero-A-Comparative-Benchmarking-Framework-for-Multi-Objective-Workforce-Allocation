# Phase 13 — Reporting & Verification

**Status:** COMPLETE  
**Commit:** (see git log)  
**Tag:** `phase-13-done`

## Summary

Implements the reporting and verification pipeline per BENCHMARK_DESIGN.md §13, RESEARCH_SPECIFICATION.md §5, and REPRODUCIBILITY.md §8:
- Markdown, CSV, and publication LaTeX tables (Table 2: Solver portfolio, Table 3: Performance indicators and runtimes across regimes, Table 4: Friedman mean ranks, Nemenyi pairwise comparisons, Sensitivity comparison, Exact solver status counts).
- Matplotlib plotting (Figures 2–5) in both high-resolution PNG (300 dpi) and PDF formats.
- `report/README_numbers.md` documenting the single source of truth mapping from `stats_summary.json` and metrics columns to paper tables/figures.
- Smoke profile stamp rule: stamps "SMOKE RUN — NOT FOR PUBLICATION" across figures and tables; omits `paper_tables/` for smoke runs.
- CLI subcommands `report` and `verify` (exit code 4 on integrity/recomputation mismatch).

## Files Created / Modified

### New files

| File | Description |
|------|-------------|
| `benchzero/reporting/__init__.py` | Reporting package exports |
| `benchzero/reporting/tables.py` | Tables 2, 3, 4 and supplementary tables (Markdown, CSV, LaTeX) |
| `benchzero/reporting/figures.py` | Figures 2, 3, 4, 5 plotting (PNG 300 dpi + PDF) |
| `benchzero/reporting/report.py` | Full report coordinator, raw file integrity check, summary Markdown and README_numbers generator |
| `benchzero/reporting/verify.py` | Full cryptographic and recomputation verification pipeline (exit 4 on failure) |
| `tests/test_report.py` | Integration tests for IN-09, IN-11, AC-P13-1, AC-P13-2, AC-P13-3 |

### Modified files

| File | Description |
|------|-------------|
| `benchzero/cli.py` | Added `report` and `verify` CLI subcommands; updated `all` pipeline |

## Test Coverage & Acceptance Criteria

| Criteria / Test ID | Description | Status |
|---|---|---|
| IN-09 | `report` fails with `ReportError` naming the corrupted file | PASS |
| IN-11 | `verify` succeeds on untouched run and fails (exit code 4) on altered file | PASS |
| AC-P13-1 | All tables (Tables 2, 3, 4, Nemenyi, Sensitivity) and figures (Figures 2, 3, 4, 5) generated | PASS |
| AC-P13-2 | Smoke stamp present on every smoke artefact; `paper_tables/` absent for smoke runs | PASS |
| AC-P13-3 | CLI `verify` exits 0 on valid run and exits 4 on hash/recomputation mismatch | PASS |

## Test Suite Status

- **222 tests passed** (including unit, solver contract, integration, stats, and reporting tests).
- `python docs/audit/consistency_audit.py` returns **TOTAL PROBLEMS: 0**.
