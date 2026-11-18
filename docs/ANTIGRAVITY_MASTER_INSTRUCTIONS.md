# ANTIGRAVITY_MASTER_INSTRUCTIONS.md

**Package version 1.2 — read this file first, completely, before opening any other file.**

---

## 0. APPROVAL STATUS — read this before anything else

**At package version 1.2, the author has approved ONE of the 21 decisions in `DECISION_REGISTER.md`: D1 (APPROVED WITH CHANGES, 2026-11-16).** Three (D8, D11-mechanism, D15) are PAPER-DERIVED; **the other 17 are PENDING AUTHOR APPROVAL.** D1 alone unlocks no phase: every phase that needs D1 also needs other pending decisions.

Consequences, binding on you:

1. Anything in this package tagged **`[PENDING Dn]`** is a *proposal*. You may read it. You may **not** implement it.
2. Before starting **any** phase, open `DECISION_REGISTER.md`, look up the phase in the gate matrix (§5 there; mirrored in the roadmap table), and copy the statuses of the listed decisions into your report. If any of them is not APPROVED (or PAPER-DERIVED), **STOP that phase**.
3. When stopped, you must **not**: write a "temporary", "provisional", "default", "placeholder" or "TODO" version; implement several alternatives behind a switch; assume the author will approve; reuse the old code's different definition "for now"; or change a pending item in the documents. Instead file a **Decision Request** (§9.3) and continue only with work that does not depend on it.
4. A decision is APPROVED **only** if the author's dated entry exists in the Approval Record (`DECISION_REGISTER.md` §6). A chat message, a commit comment or your own judgement is not approval. You never edit `DECISION_REGISTER.md`, the Approval Record, or any specification document.
5. If the author approves "with changes", the documentation team issues revised text. Implement only the revised text.
6. Implementing methodology that is still PENDING is a defect **even if all tests pass** and even if the proposal looks obviously correct.

**What you may do right now (no pending decision involved; the approval of D1 does not change this list):** Phase 0A (git, environment, requirements, pytest configuration, environment report F1–F7, decision-status report), Phase 1 `errors.py` and `fingerprint.py` only, Phase 3 (Pareto utilities and archive — dimension-agnostic), reading all documents, and filing Decision Requests or conflict reports. Everything else waits for the gate matrix.

## 1. What the project is
BenchZero is a **Python research framework** (no web application, no Django, no database) that benchmarks eight solvers — two exact (`milp_eps`, `cp_lex`), two constructive heuristics (`greedy_cost`, `list_balance`), four metaheuristics (`nsga2`, `nsga3`, `moead`, `saga`) — on a multi-objective workforce-allocation problem, on 15 generated instances, with Pareto-quality indicators (hypervolume, IGD⁺, additive ε, spread) and non-parametric validation (Friedman + Nemenyi). All results must be regenerable from stored raw solutions. The research paper `BenchZero.docx` accompanies the code; **you never edit it**. Which details of the objectives, budgets, indicators and statistics are final is determined **only** by §0 and `DECISION_REGISTER.md`.

## 2. Authority and precedence
1. `BenchZero.docx` — authoritative for scope and method wherever it is unambiguous (the paper-derived items listed in `DECISION_REGISTER.md` §4).
2. `DECISION_REGISTER.md` — the only record of which proposals are APPROVED. Where the paper is ambiguous, contradictory or mathematically wrong, only an APPROVED decision resolves it.
3. The other documents of this package — authoritative for implementation **of paper-derived and APPROVED items**. `[PENDING Dn]` text is not authoritative.
4. Existing repository code — reference only. If code and an APPROVED/paper-derived specification disagree, the specification wins.
If two documents disagree, report a **conflict** (§9.3); do not choose silently. (Tie-break guidance for the documentation team: `MATHEMATICAL_MODEL.md` for formulas, `BENCHMARK_DESIGN.md` §2 for parameter values, `PARETO_METRICS.md` for indicators, `STATISTICAL_ANALYSIS.md` for statistics.)

## 3. Canonical package and reading order
Only the 13 files in the folder named in `audit/PACKAGE_MANIFEST.md` (with the SHA-256 values listed there) are canonical. Any other copy of these documents (older ZIPs, earlier folders, partial snapshots) is **superseded and must not be used**. Verify the hashes before reading.
Reading order:
1. This file. 2. `DECISION_REGISTER.md`. 3. `RESEARCH_SPECIFICATION.md`. 4. `MATHEMATICAL_MODEL.md`. 5. `SYSTEM_ARCHITECTURE.md`. 6. `ALGORITHM_DESIGN.md`. 7. `PARETO_METRICS.md`. 8. `BENCHMARK_DESIGN.md`. 9. `STATISTICAL_ANALYSIS.md`. 10. `TESTING_STRATEGY.md`. 11. `IMPLEMENTATION_ROADMAP.md`. 12. `ACCEPTANCE_CRITERIA.md`. 13. `REPRODUCIBILITY.md`. (Background: `audit/` — `FINAL_AUDIT_REPORT.md`, `PAPER_TRACEABILITY.md`, `HANDOFF_CHECKLIST.md`.)
Read all thirteen before writing code; re-read the relevant sections at the start of every phase.

## 4. Implementation sequence
Follow `IMPLEMENTATION_ROADMAP.md` phases 0 → 15 in numerical order, subject to the gate matrix. Do not start a phase before (a) its prerequisite phases meet their acceptance criteria **and** (b) its decision gate is satisfied. Do not run the official experiment (Phase 15) before **all** decisions are resolved and the author has approved the Phase 14 report in writing.

## 5. Never change without written approval from the author
- Anything listed as a decision in `DECISION_REGISTER.md` (D1–D21), including all parameter values whose Basis names a decision.
- The research methodology: objective definitions, constraint set, Pareto space, solver portfolio, indicators, statistical procedure, instance suite and generator RNG sequence.
- The claims policy (`RESEARCH_SPECIFICATION.md` §5).
- `BenchZero.docx`, the Approval Record, the register and the specification documents.
- Forbidden additions: new solvers, tuning, web/DB layers, unlisted dependencies, constraint relaxation to make instances solvable, budget changes to obtain better results, "improving" the CP model with ε-sweeps, extra objectives.
Allowed without approval: refactoring inside a module, output-preserving performance optimisation (proved by tests), additional tests that do not encode a pending decision, clearer error messages.

## 6. Mandatory pre-phase checklist (copy into the report at the start of each phase)
```
Phase NN gate (DECISION_REGISTER §5): D.., D.., D..
Statuses read from DECISION_REGISTER.md today: D.. = APPROVED (date) | PAPER-DERIVED | PENDING
Result: GO | NO-GO (blocked by D..)
Paper-derived items used: ...
Pending items NOT implemented: ...
```
Mandatory self-check before every commit: scan your diff for any formula, parameter value, algorithm detail, status vocabulary or output format whose basis is a PENDING decision. If found, **revert it**.

## 7. How to test and verify each phase
1. Write tests together with code (IDs in `TESTING_STRATEGY.md`); tests that depend on a decision (`TESTING_STRATEGY.md` §11) are written only after that decision is APPROVED.
2. After each task group run the phase's tests; after each phase run the whole suite (`pytest -m "not slow" -q`, plus `slow` tests where the roadmap names them).
3. Copy the **actual** command and its summary line into the report. Use the vocabulary **Passed / Failed / Skipped / Not executed / Blocked by environment**.
4. Never delete, weaken or skip a failing test. If a test looks wrong, file a conflict report.
5. Hand-check at least one expected value of each new formula against the specification (T0 in `MATHEMATICAL_MODEL.md` §11, once its decisions are approved).
6. Never fabricate numbers. Every benchmark number, p-value, runtime or figure comes from an executed run and is quoted with its source file. Smoke-profile results are never research results.
7. Verify library facts in your own environment (Roadmap Phase 0, F1–F7); if a fact is false, stop and report.

## 8. Engineering rules
- Python ≥ 3.10 (version pinned in `requirements.lock`); type hints on public functions; docstrings stating inputs, outputs, raises; no `print` outside `cli.py`; stdlib `logging`; no bare `except`; no global mutable state except the documented RNG reseeding.
- All parameters via `ExperimentConfig`; no registry parameter hard-coded in algorithm code.
- Raw results are written once and never edited; derived artefacts are pure functions of raw data.
- Commit per task group, tag per phase (`phase-NN-done`); messages `phase-NN: <summary>`. Every commit touching code governed by a decision must come **after** that decision's approval date (checked by AC-G-13).

## 9. Reporting

### 9.1 Progress report (after every phase; `reports/phase-NN.md`)
```
Phase NN — <title>
Pre-phase checklist (§6): <pasted>
Status: Done | Blocked | Partially done
Criteria (ACCEPTANCE_CRITERIA): AC-… Met / Not met / Not executed / Blocked (reason)
Files created/changed: <list>
Commands run and results: <exact commands, exact summary lines>
Deviations from the specification: none | <list with reason>
Unresolved issues / risks: <list>
Decision Requests filed: <list or none>
Next phase gate satisfied: yes/no (why)
```

### 9.2 Change record (every non-trivial modification of existing code)
File · previous behaviour · problem · new behaviour · reason (specification reference + decision status) · tests executed and results · remaining limitation.

### 9.3 Decision Request / conflict report
```
DR-<n>: <one-line title>
Where: <documents/sections or code locations>
What is pending, conflicting or missing: <facts, quoted values>
Options: A … B … (consequences for results, effort, claims)
Recommendation: <one option and why>
Blocking: which phases/tasks wait for this
```
Do not guess: if the documents do not determine an implementation detail, stop that task and file a Decision Request.

## 10. Reuse map for the existing repository (actions on gated modules wait for their gate)

| Existing file | Action | Gate |
|---|---|---|
| `benchzero/config.py` (import-time globals) | replace by `config.py` (`ExperimentConfig`) | D21 and the parameter decisions |
| `benchzero/instance/instance.py` | refactor (SA §4.1) | D20 |
| `benchzero/instance/generator.py` | refactor **without changing behaviour**; golden fingerprints first | D20 |
| `benchzero/instance/objectives.py` | superseded by `model/objectives.py`; delete after tests pass | D1, D2, D4 |
| `benchzero/instance/pareto.py` | superseded by `pareto/dominance.py` (Phase 3) and `metrics/` | Phase 3: none; metrics: D4, D7 |
| `benchzero/solvers/base.py` | rewrite (SA §4–5) | D3, D21 |
| `benchzero/solvers/heuristic_greedy.py` | rewrite as `heuristics/greedy_cost.py` | D16, D21 |
| `benchzero/solvers/meta_nsga2.py` | rewrite as `meta/common.py` + `meta/nsga2.py` | D2, D4, D6, D10, D13, D16 |
| `tests/` (6 existing tests) | keep until each is superseded, then delete in the same commit | — |
| `configs/instances.json` | keep the `instances` list; delete the `experiment` key | 0B gate |
| `docs/SPEC.md` | delete (replaced by this package) | none (0A) |
| `BenchZero.docx` | untouched | — |

## 11. Quick reference
Decisions D1–D21 and statuses: `DECISION_REGISTER.md` · Parameters: `BENCHMARK_DESIGN.md` §2 (Basis column) · Tests: U-, SV-, IN-, AR-, RG- (`TESTING_STRATEGY.md`), PM- (`PARETO_METRICS.md`), ST- (`STATISTICAL_ANALYSIS.md`) · Acceptance: AC-Pn-k, AC-G-k · Phases 0–15 (`IMPLEMENTATION_ROADMAP.md`) · Paper traceability and known paper defects: `audit/PAPER_TRACEABILITY.md`.
