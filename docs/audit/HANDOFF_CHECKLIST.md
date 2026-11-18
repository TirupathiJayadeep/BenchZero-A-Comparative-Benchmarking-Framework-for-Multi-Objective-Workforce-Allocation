# HANDOFF_CHECKLIST.md — before and at hand-over to Antigravity (package v1.2)

Legend: ☑ done by the documentation team (evidence given) · ☐ action for the **author** · ◻ action for **Antigravity** at its first session.

## A. Package integrity (documentation team)
- ☑ One canonical version: the 13 files in the v1.1 folder/ZIP; older ZIPs (`files.zip`, `files__1_.zip` = v1.0) and the standalone `PARETO_METRICS.md` are superseded (`FINAL_AUDIT_REPORT.md` §1).
- ☑ SHA-256 of every canonical file listed in `PACKAGE_MANIFEST.md`.
- ☑ No decision is described as approved except where `DECISION_REGISTER.md` records the author's dated approval (currently **D1 only**, approved with changes 2026-11-16); the only status table is `DECISION_REGISTER.md`; every proposal is tagged `[APPROVED Dn]`; status banner in every document.
- ☑ Master instructions contain the approval rules (§0), pre-phase checklist (§6) and Decision Request template (§9.3).
- ☑ Gate matrix = roadmap table = per-phase gate lines = Basis column (script check, 0 problems).
- ☑ Every phase has Files, Prerequisites, Tasks, Expected outputs, Tests, Completion criteria, Decision gate.
- ☑ All eight solvers specified; f1–f4 and the 3-D evaluation defined consistently (subject to D1, D2, D4).
- ☑ Django is excluded: it appears only as a forbidden dependency.
- ☑ Paper traceability (55 clauses) and the list of paper defects delivered.

## B. Decisions (author) — nothing downstream can start without these
- ☐ Read `DECISION_REGISTER.md` §3 (21 decisions) and enter a dated decision for each of the 17 remaining PENDING items in §6 (D1 was approved with changes on 2026-11-16) (`APPROVED`, `APPROVED WITH CHANGES: …`, or `REJECTED: …`). Partial approval is allowed; the gate matrix shows which phases it unlocks.
- ☐ Confirm or object to the adopted reading of D8 (reference front per instance).
- ☐ Priority order suggested to unlock work quickly: **D20, D21** (Phase 1, 4) → **D2, D4** (Phase 2; D1 is already approved) → **D3, D16** (Phases 4–5) → **D7, D9** (Phase 6) → **D6, D10, D13** (Phases 7–8) → **D5, D17, D18** (Phases 9–10) → **D14** (Phase 11) → **D12, D19** (Phases 12–13).
- ☐ If any decision is changed or rejected, return the register to the documentation team: the affected sections (register §7) must be revised **before** Antigravity starts the dependent phase.

## C. Paper (author only; Antigravity never touches `BenchZero.docx`)
- ☐ After the decisions are settled, correct the paper (list in `RESEARCH_SPECIFICATION.md` §8 and `PAPER_TRACEABILITY.md` rows marked PAPER-DEFECT).
- ☐ Replace all results (Tables 3–4, Figures 2–5, abstract numbers) with outputs of the official run (`stats_summary.json`); nothing in the draft is reproducible from existing code.

## D. What to give Antigravity
- ☐ The v1.1 ZIP only (verify hashes against `PACKAGE_MANIFEST.md`); delete or quarantine all older documentation copies.
- ☐ The existing repository (reference only), including `BenchZero.docx` read-only.
- ☐ A statement of the Python version and operating system of the target machine, and — only if parallel runs are wanted — the number of **physical** cores (`physical_cores`, D14).

## E. Antigravity's first session (in this order)
- ◻ Verify SHA-256 hashes; read the 13 documents in the order of `ANTIGRAVITY_MASTER_INSTRUCTIONS.md` §3.
- ◻ Perform Phase 0A: git baseline tag, virtual environment, `requirements.txt`/`requirements.lock`, `pytest.ini`, run the 6 existing tests, verify F1–F7 in the target environment, write `docs/ENVIRONMENT_REPORT.md`.
- ◻ Write the Phase 0 report including the decision statuses read from the register (AC-P0-5) and the resulting GO/NO-GO per phase.
- ◻ Optionally perform the ungated parts: Phase 1 `errors.py` and `fingerprint.py` (and the golden fingerprint file only if D20 is APPROVED), Phase 3.
- ◻ File Decision Requests for anything unclear; do not start any gated phase.

## F. Go / no-go summary at v1.2 (D1 approved; no phase gate fully satisfied)

| Phase | Status | Needs |
|---|---|---|
| 0A | GO | — |
| 0B | NO-GO | D2, D4, D5, D6, D7, D14, D16, D17, D21 |
| 1 | partial GO (`errors.py`, `fingerprint.py`) | D20, D21 |
| 2 | NO-GO | D1, D2, D4 |
| 3 | GO | — |
| 4–14 | NO-GO | see roadmap table |
| 15 | NO-GO | all of D1–D21 and approval of the Phase 14 report |

## G. Re-running the documentation audit (optional)
`python audit/consistency_audit.py` (from the package root) re-checks decision/gate/test/acceptance/section consistency and prints `TOTAL PROBLEMS: 0` when the package is internally consistent. Re-run it after any edit of the documents.
