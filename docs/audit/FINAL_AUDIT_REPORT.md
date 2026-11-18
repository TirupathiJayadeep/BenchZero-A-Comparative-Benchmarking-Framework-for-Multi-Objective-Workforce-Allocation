# FINAL_AUDIT_REPORT.md — BenchZero documentation package, audit of v1.0 and corrections in v1.1

Scope: standalone Python research framework (Django is excluded and is not referenced anywhere in the package except as a *forbidden dependency*). Audited against `BenchZero.docx`. No code was written; no methodology was changed.

## 1. Version control — which package is canonical

| Item received | Content | Verdict |
|---|---|---|
| `files__1_.zip` (2026-11-13 05:15) | 12 documents, byte-identical to the folder delivered in the previous step (**v1.0**) | the latest *complete* package → audited, corrected, **superseded by v1.1** |
| `files.zip` | 4 documents (RESEARCH_SPECIFICATION, SYSTEM_ARCHITECTURE, ALGORITHM_DESIGN, MATHEMATICAL_MODEL) — an earlier partial snapshot, not identical to v1.0 | **superseded; must not be used** |
| `PARETO_METRICS.md` (standalone) | byte-identical to the file inside v1.0 | duplicate; superseded by the v1.1 file |
| **v1.1 folder / ZIP** (this deliverable) | 13 canonical documents + `audit/` | **the only canonical version**; hashes in `audit/PACKAGE_MANIFEST.md` |

## 2. Verdict
v1.0 was structurally sound but **not safe to hand over**: it presented unapproved proposals as binding specification, told the implementer that baseline decisions were "in force now", and contained several internal contradictions. v1.1 fixes all findings below that can be fixed without the author. What remains is the author's: **18 decisions are PENDING AUTHOR APPROVAL** (3 are PAPER-DERIVED), so only Phase 0A, the free part of Phase 1 and Phase 3 may start.

## 3. Audit results by requested check

| # | Check | Result |
|---|---|---|
| 1 | Cross-document consistency | Automated checks (13 documents): 0 dangling decision, test, acceptance, section or gate references after fixes; 3 problems were found in the first v1.1 run and fixed (gate/Basis mismatch ×1, stale section reference ×1, banner ×1). Contradictions found in v1.0 are listed in §4 |
| 2 | Comparison with `BenchZero.docx` | 55 clauses traced (`PAPER_TRACEABILITY.md`): 22 AS-WRITTEN, 11 EXTENDED, 12 DEVIATION, 8 PAPER-DEFECT, 2 OUT-OF-SCOPE; every deviation tied to a pending decision |
| 3 | All eight algorithms present and specified | Yes: `milp_eps`, `cp_lex` (ALGORITHM_DESIGN §6–7), `greedy_cost`, `list_balance` (§3–4), `nsga2`, `nsga3`, `moead`, `saga` (§5). Each has inputs, parameters, pseudocode, termination, status mapping, edge cases and tests. The paper gives only one-line mechanisms; the detail added is registered as D13, D16, D17 (all PENDING) |
| 4 | Four objectives and 3-D Pareto evaluation | f1, f2, f3, f4 are defined once (MATHEMATICAL_MODEL §5) and used identically in ALGORITHM_DESIGN, TESTING (T0 oracle), PARETO_METRICS (3-D), STATISTICAL_ANALYSIS. **The three-dimensional evaluation deviates from the paper's four-objective formulation (D4) and f3/f4 deviate from Eq. 4–5 (D1, D2): all PENDING** |
| 5 | Budgets, statuses, metrics, statistics, acceptance | Budgets: 30,000 evaluations / 600 s (metaheuristics), 3,600 s shared (exact) — identical in BENCHMARK_DESIGN §2, ALGORITHM_DESIGN, TESTING SV-30…36, ACCEPTANCE. Statuses: one precedence rule now (SYSTEM_ARCHITECTURE §4.2), used by ALGORITHM_DESIGN, PARETO_METRICS §8, TESTING SV-64. Metrics/statistics formulas: single definitions, 130 test IDs with verified expected values. 51 acceptance criteria map to phases |
| 6 | Every phase has prerequisites, outputs, tests | v1.0: 15 of 16 phases lacked "Expected outputs"; Phase 15 lacked files, prerequisites, tests. v1.1: all 16 phases have Files, Prerequisites, Tasks, Expected outputs, Tests, Completion criteria and a Decision gate (checked by script) |
| 7 | Contradictions, missing requirements, unsupported assumptions | §4–§6 |
| 8 | Can Antigravity implement without inventing decisions | §7 |

## 4. Contradictions and defects found in v1.0 (all fixed in v1.1 unless stated)

| ID | Severity | Where (v1.0) | Finding | Resolution in v1.1 |
|---|---|---|---|---|
| AU-01 | **Critical** | MASTER §2 | "Items marked BASELINE are in force now" — contradicts the author's approval status | MASTER §0 rewritten: no decision is approved; STOP rules; forbidden "provisional" implementations |
| AU-02 | **Critical** | RESEARCH_SPEC §4 | Status vocabulary BASELINE/PAPER/NEW; D8, D11, D12, D15 labelled "PAPER/SPEC" although `docs/SPEC.md` is not the paper | New `DECISION_REGISTER.md`: PAPER-DERIVED / PENDING AUTHOR APPROVAL / APPROVED / REJECTED, types CORRECTION / NEW / INHERITED, paper quotes, gates, Approval Record |
| AU-03 | **Critical** | all technical documents | Pending proposals written as binding specification, untagged | Status banner in every document; `[APPROVED Dn]` tags on every affected section/heading (65 tags) |
| AU-04 | **Critical** | Roadmap | No phase gating on approvals; Phase 0 would write pending values into `experiment.json`; Phase 2 hard-codes f3/f4 | Gate matrix (register §5), roadmap table column and per-phase gate lines (consistency checked by script), Phase 0 split into 0A/0B, cumulative gates |
| AU-05 | High | Register v1.0 | Material unapproved choices were not registered (algorithm details, exact-solver details, MILP backend vs "single-threaded" claim, statistics additions, instance suite, run-protocol conventions) | D16–D21 added |
| AU-06 | High | ALGORITHM_DESIGN §5.1/§6.3/§7.2, TESTING SV-34, PARETO §8 | `TIME_LIMIT` vs `NO_FEASIBLE_FOUND` ambiguous when a capped run is empty → SV-34 could be flaky; metrics keyed on status | Single precedence rule (SA §4.2); emptiness read from `n_feasible`; SV-64 added |
| AU-07 | High | Roadmap/Register | Phase 3 called approval-independent yet depended on Phase 2; PM-17 (T0 front) needs the objectives; Phase 4 needs the model | Phase 3 depends only on `errors.py`; PM-17 moved to Phase 6; Phase 4 depends on Phases 2 and 3 |
| AU-08 | High | ACCEPTANCE AC-G-6 | Determinism criterion impossible whenever a time-limited run changes the reference front | Compare raw F arrays; compare metrics only on instances without TIME_LIMIT runs |
| AU-09 | High | RESEARCH_SPEC §4 | References to non-existent parameter IDs (BENCHMARK_DESIGN P-03, P-05, P-06) | Table removed; Basis column in BENCHMARK_DESIGN §2 |
| AU-10 | High | Roadmap | Missing "Expected outputs" (Phases 1–14) and incomplete Phase 15 | Added |
| AU-11 | Medium | Paper vs docs | Deviations not enumerated (e.g. paper penalises infeasible solutions via f4 inside the fronts; population 100 vs MOEA/D N = 28; payoff-table normalisation vs reference front; "single-threaded" vs HiGHS) | `PAPER_TRACEABILITY.md`; paper basis column in the register |
| AU-12 | Medium | RESEARCH_SPEC §6 | "Hypotheses stated in the paper" — the paper states results, not hypotheses | Relabelled "claims made in the draft, treated as hypotheses" |
| AU-13 | Medium | Roadmap Phase 0 | CP-SAT API facts not verified | F7 added; F1–F7 confirmed in the documentation team's sandbox (pymoo 0.6.2, SciPy 1.18.1, OR-Tools 9.15); implementer must repeat |
| AU-14 | Medium | RESEARCH_SPEC §5 / SV-63 | `guarantee_text` wording unspecified → implementer would invent claims text | Exact templates in RESEARCH_SPECIFICATION §5.1; SV-63 requires exact strings |
| AU-15 | Medium | BENCHMARK §9 | Runtime of NOT_RUN records unspecified | NaN, excluded from runtime aggregates (D21) |
| AU-16 | Medium | SA | Paper's Execution Manager layer and `solve → ParetoSet` contract not mapped | Mapping paragraph in SA §5 |
| AU-17 | Medium | Roadmap Phase 13 | Table/figure mapping and Figure 4's instance unspecified | BENCHMARK_DESIGN §13 (Figure 4 = instance M1, D19) |
| AU-18 | Medium | ACCEPTANCE | Performance thresholds asserted without calibration (AC-P2-3, AC-P3-2) | Marked provisional; a miss is reported, never silently loosened |
| AU-19 | Medium | BENCHMARK §2 | Origin of each parameter not recorded | Basis column (PAPER / Dn / ENG) |
| AU-20 | Low | several | Stale "12 files" counts; reading order lacked the register | 13 canonical documents; MASTER §3 order updated |
| AU-21 | Low | version control | Competing partial snapshot (`files.zip`) | Declared superseded in §1 and in `PACKAGE_MANIFEST.md` |

## 5. Missing requirements
- Everything that could be specified without the author has been added (AU-10, 13–17). **No missing requirement blocks implementation beyond the pending decisions.**
- Paper requirements that cannot be implemented as written and need the author: f3/f4 definitions, four-objective dominance, shared-versus-per-point exact budget, the 10-versus-15-instance ranking, payoff-table normalisation on large instances (D1, D2, D4, D5, D7, D12).

## 6. Unsupported assumptions and how the package treats them

| Assumption | Treatment |
|---|---|
| Exact solvers finish (or give useful incumbents) within 3,600 s on medium instances | Unknown; statuses recorded per sub-problem; claims policy forbids optimality claims without status OPTIMAL |
| HiGHS via SciPy is deterministic and single-threaded | Not guaranteed (no thread option in `scipy.optimize.milp`); caveat recorded in manifest/report; backend choice is D18 |
| CP-SAT with `num_workers = 1` is deterministic | Plausible; tested by SV-57 on small instances; time-limited stages are machine dependent (L3 reproducibility) |
| Performance thresholds (evaluation, non-dominated filtering) | Provisional (AU-18) |
| pymoo/OR-Tools/SciPy API facts | Verified in the documentation team's sandbox only; implementer must re-verify (Phase 0, F1–F7) |
| Sampled ε-grid or 6 lexicographic points approximate the Pareto set | Stated explicitly; never called "the Pareto front" |
| The 15 inherited instances are the intended suite | D20 asks the author to confirm |

## 7. Can Antigravity implement each phase without inventing important decisions?

| Phase | State at v1.1 | Blocked by | Residual implementer latitude (non-methodological) |
|---|---|---|---|
| 0A | **Ready** | — | file layout of the environment report |
| 0B | Blocked | D2, D4, D5, D6, D7, D14, D16, D17, D21 | — |
| 1 | `errors.py`, `fingerprint.py` ready; rest blocked | D20, D21 (+0B) | wording of error messages |
| 2 | Blocked | D1, D2, D4 | vectorisation details |
| 3 | **Ready** | — | internal data layout of the archive |
| 4 | Blocked | D3, D21 (+2) | dataclass field order, JSON serialisation of enums |
| 5 | Blocked | D16, D21 | — |
| 6 | Blocked | D4, D7, D9, D21 | — |
| 7 | Blocked | D2, D4, D6, D10, D13, D16 | pymoo `Population` API usage (must follow installed version; tests SV-20…24 guard semantics) |
| 8 | Blocked | same as 7 | — |
| 9 | Blocked | D1, D3, D4, D5, D17, D18 | sparse-matrix assembly details |
| 10 | Blocked | D1, D3, D4, D5, D17 | CP-SAT variable naming |
| 11 | Blocked | D5, D6, D14, D18, D21 | log message wording, CLI help text |
| 12 | Blocked | D4, D12, D19 | — |
| 13 | Blocked | D3, D19 | figure styling (colours, fonts) |
| 14 | Blocked | all of the above | — |
| 15 | Blocked | all D1–D21 + author's approval of Phase 14 | — |
Once the relevant decisions are APPROVED, each phase specifies files, formulas, pseudocode, parameters, tests with expected values and acceptance criteria; the remaining latitude is cosmetic. If the author approves a decision *with changes*, the affected sections (register §7 lists them) must be revised before that phase starts.

## 8. Verification evidence
- Automated audits (`audit.py`, `audit2.py`, kept by the documentation team): decision register complete (21 rows, 18 pending, 3 paper-derived; Approval Record rows = pending set); gate matrix equals the roadmap table and the per-phase gate lines; 0B gate equals the union of Basis decisions; 130 test IDs defined and all references resolve; 51 acceptance criteria resolve; all phases have the seven required fields; no occurrence of "BASELINE", "in force" or "author-approved" outside the register/master; every pending decision has an inline tag.
- Numerical oracles recomputed independently (hypervolume vs pymoo, Friedman vs SciPy, Nemenyi critical values, T0 brute-force front).
- Library facts F1–F7 confirmed in the sandbox (pymoo 0.6.2, SciPy 1.18.1, OR-Tools 9.15): milp options and result fields; PolynomialMutation/SBX probability semantics (including the mutation defect in the old code); termination classes; Das-Dennis 28/84 rows; NSGA-III with population 100 > 28 reference directions runs and stops at exactly E evaluations; CP-SAT API and statuses.
- Not verified (cannot be, without the author or without running): tractability of exact solvers on medium instances; reproducibility levels L1–L3 on the implementer's machine.

## 9. Remaining risks for the author
1. D4 (three objectives) changes the paper's stated contribution; if rejected, the 3-D-specific parts of the package must be regenerated (register §7).
2. D3 restricts what the paper may say about exact solvers ("optimal / proven bound" in Table 2).
3. MOEA/D with 28 sub-problems departs from "population 100" (D6).
4. All numbers in the draft paper are unreproducible and must be replaced by regenerated results.

## 10. Addendum — changes after v1.1 (package v1.2)
- **2026-11-16: D1 APPROVED WITH CHANGES** by the author (verbatim record in `AUTHOR_DECISION_LOG.md`). Incorporated: skill values defined as additive capacities (not proficiency percentages) with the explicit non-compensation and no-surplus-credit rules (MATHEMATICAL_MODEL §1, §2, §5.3); worked examples and T0 breakdown updated; three new tests (U-23…U-25) and a validation rule change (skills ≥ 0, no upper bound); register, master instructions, roadmap and acceptance references updated; paper replacement text prepared in `PAPER_PATCH_D1.md`.
- Approval count is now 1 of 21; 17 decisions remain PENDING AUTHOR APPROVAL. Sections 2, 3 and 7 above describe v1.1 and are kept as the audit record of that version.
