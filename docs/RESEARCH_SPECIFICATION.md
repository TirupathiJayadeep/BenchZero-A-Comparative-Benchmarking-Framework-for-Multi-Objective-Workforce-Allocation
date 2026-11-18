# RESEARCH_SPECIFICATION.md

**Project:** BenchZero — comparative benchmarking framework for multi-objective workforce allocation
**Package version of this blueprint:** 1.2 (D1 approved with changes)
**Approval status:** decisions D1–D21 are tracked **only** in `DECISION_REGISTER.md`; at the time of this version **only D1 is APPROVED (with changes, 2026-11-16)**; D8, D11-mechanism and D15 are PAPER-DERIVED; the other 17 are PENDING. Text tagged `[APPROVED Dn]` anywhere in this package is a proposal, not an instruction.
**Audience:** the implementing agent (Antigravity) and the project author
**Read order position:** 3 of 13 (after `ANTIGRAVITY_MASTER_INSTRUCTIONS.md` and `DECISION_REGISTER.md`)

---

## 1. Purpose and scope

BenchZero is a **Python research framework** (not a web application) that:

1. generates parameterized multi-objective workforce-allocation instances (small / medium / large);
2. runs eight solvers from three families behind one uniform adapter interface;
3. evaluates every solver with the same Pareto-quality indicators (hypervolume, IGD+, additive ε-indicator, spread);
4. validates the comparison with a Friedman test and Nemenyi post-hoc analysis;
5. stores every raw result so that all tables and figures of the paper can be regenerated from disk.

### 1.1 In scope
Instance generator, mathematical model, 8 solvers, 4 indicators, benchmark runner, result storage, statistics, report generation, tests, reproducibility tooling.

### 1.2 Out of scope (must NOT be built)
- Any web framework, Django, REST API, database, authentication, dashboard or GUI.
- Memory profiling, GPU code, distributed execution beyond local multiprocessing.
- Solvers other than the eight listed in §3.
- Hyper-parameter tuning, automatic algorithm configuration, learning-based methods.
- Real-world or proprietary datasets (instances are synthetic).
- Any change to the research methodology without written approval (see §4 and `ANTIGRAVITY_MASTER_INSTRUCTIONS.md` §5).

## 2. Authority and precedence

1. `BenchZero.docx` (final research paper) — authoritative for objectives, problem statement, solver portfolio, indicators, statistical method, experimental design.
2. `DECISION_REGISTER.md` — the **only** place where the status of a decision is recorded. Where the paper is ambiguous, internally inconsistent or mathematically incorrect, a documented proposal becomes binding **only after** the author records APPROVED there.
3. The other documents of this package — authoritative for implementation **of paper-derived and APPROVED items only**. Anything tagged `[APPROVED Dn]` is a proposal.
4. Existing code under `benchzero/` and `docs/SPEC.md` — **reference only**. Where they disagree with this package, this package wins (once the relevant decisions are approved). `docs/SPEC.md` is to be replaced by this package (Phase 0A).

The implementing agent must **never edit `BenchZero.docx`** and must **never copy numbers from the paper into code, tests or reports**. All result numbers come from executed runs.

## 3. Required solver portfolio (from the paper)

| Key | Display name | Family | Guarantee statement (allowed wording; exact rows are **[APPROVED D3]** proposals) |
|---|---|---|---|
| `milp_eps` | MILP+ε-con. | exact | Per-point optimality **for the MAD-proxy model only** (D3) |
| `cp_lex` | CP model | exact | Per-point lexicographic optimality **for the quantized true-std model** (D3, D11) |
| `greedy_cost` | Greedy-Cost | heuristic | None |
| `list_balance` | List-Balance | heuristic | None |
| `nsga2` | NSGA-II | metaheuristic | None for finite runs (asymptotic behaviour is theoretical only) |
| `nsga3` | NSGA-III | metaheuristic | same |
| `moead` | MOEA/D | metaheuristic | same |
| `saga` | SA-GA hybrid | metaheuristic | same |

## 4. Decision register

The register lives in **`DECISION_REGISTER.md`** (single source of truth; 21 decisions D1–D21; statuses PAPER-DERIVED / PENDING AUTHOR APPROVAL / APPROVED / REJECTED; gate matrix per phase; author's Approval Record). This document does **not** restate decision statuses, to avoid two competing tables. Approved so far: **D1** (f3 as the aggregate team skill-capacity shortfall, with the author's clarification that s_ik are additive capacities and not proficiency percentages). Still pending: objective definition f4 (D2), exact-solver handling of f2 (D3), three-dimensional Pareto space (D4), exact and metaheuristic budgets (D5, D6), indicator normalization (D7), spread (D9), archives (D10), ranking convention (D12), custom MOEA/D and SA-GA (D13), parallel policy (D14), algorithm/operator details (D16), exact-solver details (D17), MILP backend (D18), statistics/reporting additions (D19), instance suite (D20), run-protocol conventions (D21).

## 5. Claims policy (binding for all generated text, tables, figure captions; wording for exact solvers is **[APPROVED D3]**)

**Allowed**
- "Solver X attained mean relative HV of … over … instances (seeds …)" — numbers copied from stored result files.
- "The Friedman test rejected / did not reject equal mean ranks (χ² = …, df = …, p = …, N = …, k = …)".
- "Solver A and B differ by more than the Nemenyi critical difference" **only** when |ΔR| > CD.
- For exact solvers: "point *p* was proven optimal for model *M* (status OPTIMAL, gap ≤ tol)".

**Forbidden**
- "Optimal", "proven optimal" or "exact Pareto front" for any solver without the qualifier **"for model M"** and without status OPTIMAL for the point concerned.
- Calling an ε-grid or lexicographic point set "the Pareto front". It is a **sample of Pareto-optimal points of model M**; completeness is not proven.
- Stating that a MILP+ε solution is optimal for true f2 (only the proxy was optimized).
- Reporting a p-value as "0" or "≈ 0"; always print the computed value (scientific notation) or "< 1e-16" if below machine precision.
- Any number in text that is not produced by `benchzero report` from stored runs.

### 5.1 Guarantee-text templates (used by `guarantee_text(result)`; **[APPROVED D3, D21]**)
Exact point, status OPTIMAL: `"point {point_id}: proven optimal for model {model} (relative gap ≤ {gap_tol}); not a statement about the original problem"`.
Exact point, status FEASIBLE: `"point {point_id}: feasible for model {model}; optimality not proven (gap {gap})"`.
Exact point, any other status: `"point {point_id}: no solution ({status})"`.
Exact run summary: `"{n_optimal} of {n_points} sub-problems proven optimal for model {model}; the point set is a sample of Pareto-optimal points of that model, not a proven complete Pareto front"`.
Heuristic / metaheuristic: `"no optimality guarantee"`.
Unit tests (SV-63) must assert these exact strings.

## 6. Claims made in the draft paper (to be treated as hypotheses, NOT assumed)

The draft's results section asserts: (H1) exact solvers give the best hypervolume on small instances but their runtime grows steeply; (H2) constructive heuristics are fastest and weakest; (H3) NSGA-III gives the best runtime–quality trade-off on medium/large instances. These statements are **outputs of the draft's (unreproducible) experiments**, not requirements. The framework must report whichever outcome the data show. No document, test or default configuration may encode the expected outcome.

## 7. Requirements traceability (paper → blueprint → phase)

| Paper requirement | Blueprint location | Phase (see gate matrix in `DECISION_REGISTER.md` §5) |
|---|---|---|
| Parameterized instance generator, 3 scale regimes, skill heterogeneity, demand variability | BENCHMARK_DESIGN §3–4 | 1 |
| Formal WAP model (variables, objectives, constraints) | MATHEMATICAL_MODEL §3–7 | 1, 2 |
| Uniform solver-adapter interface | SYSTEM_ARCHITECTURE §5 | 3 |
| Greedy-Cost, List-Balance | ALGORITHM_DESIGN §3–4 | 4 |
| NSGA-II, NSGA-III, MOEA/D, SA-GA | ALGORITHM_DESIGN §5 | 5, 6 |
| MILP + augmented ε-constraint | ALGORITHM_DESIGN §6 | 8 |
| CP model with lexicographic ordering | ALGORITHM_DESIGN §7 | 9 |
| HV, IGD+, additive ε, spread | PARETO_METRICS | 7 |
| Friedman + Nemenyi | STATISTICAL_ANALYSIS | 11 |
| 15 instances, 3 seeds, budgets, feasibility rate | BENCHMARK_DESIGN | 10, 13 |
| Reproducible framework | REPRODUCIBILITY | all |
| NP-hardness statement | MATHEMATICAL_MODEL §9 | (paper text only) |

## 8. Paper alignment tasks (for the human author; NOT for the implementing agent)

Full clause-by-clause traceability (including every deviation from the paper) is in `audit/PAPER_TRACEABILITY.md`. After the author resolves the decisions in `DECISION_REGISTER.md`, the author must update `BenchZero.docx`: Eq. (1) definition; Section 3 notation (no "machine" wording, c_i = capacity, ρ_i = hourly cost); Eq. (4) per the approved D1 (including the explicit skill-capacity assumption, `audit/PAPER_PATCH_D1.md`) and Eq. (5) per D2; the NP-hardness proof per MATHEMATICAL_MODEL §9; constraint (r_j not r_min); equation numbers and cross-references; Table 1; Algorithm 1 inputs; contribution 3 wording; all results (Tables 3–4, Figures 2–5, abstract numbers) regenerated from real runs; reference list corrections (refs 4, 13, 14 have wrong titles/authors; refs 7 and 10 must be verified or removed; ref 15 uncited).

## 9. Glossary

- **Instance** — one synthetic WAP data set generated from a config entry.
- **Feasible solution** — satisfies C1–C4 of MATHEMATICAL_MODEL §4 (f4 ≤ `feas_tol`).
- **Run** — one (instance, solver, seed) execution.
- **Reference front R(I)** — non-dominated union of all feasible solutions found on instance I by any solver/seed.
- **Relative HV** — HV(A)/HV(R) in normalized space.
- **Model M** — the exact mathematical program actually handed to an exact backend (`milp_mad_proxy` or `cp_true_std_quantized`).
