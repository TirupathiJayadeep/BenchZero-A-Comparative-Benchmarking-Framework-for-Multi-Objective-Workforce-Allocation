# PAPER_TRACEABILITY.md — `BenchZero.docx` → documentation package v1.2

Clause-by-clause mapping of the research paper to the documentation. **Relation codes:** AS-WRITTEN (documentation follows the paper); EXTENDED (paper silent on detail; detail added, status per the decision); DEVIATION (documentation proposes something different from the paper — PENDING AUTHOR APPROVAL); PAPER-DEFECT (the paper is wrong or garbled; the documentation uses a corrected form and the paper must be edited by the author); OUT-OF-SCOPE.
Decision statuses are those of `DECISION_REGISTER.md`; at package v1.2 only D1 is APPROVED (with changes, 2026-11-16); D8, D11-mechanism and D15 are PAPER-DERIVED; the rest are PENDING.

## A. Contributions, scope and instances

| # | Paper clause | Paper says | Documentation | Relation | Decision |
|---|---|---|---|---|---|
| 1 | Contribution (i) | parameterized generator, three regimes, controllable skill heterogeneity and demand variability | BENCHMARK_DESIGN §3–4 | EXTENDED (exact table and distributions inherited from existing config) | D20 |
| 2 | Contribution (ii) | uniform adapter for exact, heuristic and metaheuristic solvers | SYSTEM_ARCHITECTURE §5; ALGORITHM_DESIGN | AS-WRITTEN | — |
| 3 | Contribution (iii) | common Pareto indicators + Friedman/Nemenyi | PARETO_METRICS; STATISTICAL_ANALYSIS | AS-WRITTEN (3-D space, see #16) | D4 |
| 4 | Abstract, contribution 1, conclusion | **four** conflicting objectives | MATHEMATICAL_MODEL §6 (three objectives + feasibility measure) | DEVIATION | D4 |
| 5 | Abstract, §Experimental setup | 15 instances, 10–500 workers, 3–40 tasks, 5 per regime | BENCHMARK_DESIGN §3 | AS-WRITTEN (n set {10,25,50,100,200,300,500}, m 3–40, K = 5, ρ_avail 0.5–0.9) | D20 for σ values and seeds |
| 6 | Contribution 3 text | garbled sentence; "10, 50, 150, 500 worker-instances" | BENCHMARK_DESIGN §3 | PAPER-DEFECT (contradicts the instance set in the setup section) | — |

## B. Problem formulation (Section 3)

| # | Paper clause | Paper says | Documentation | Relation | Decision |
|---|---|---|---|---|---|
| 7 | Sets/parameters | contains leftover "machine" wording; symbol c_i used both for capacity and cost | MATHEMATICAL_MODEL §1 (c_i capacity, ρ_i hourly cost, no machine wording) | PAPER-DEFECT | — |
| 8 | Eq. (1) | definition of x_ij garbled ("2, if … NOT assigned") | MATHEMATICAL_MODEL §3 (x_ij ∈ {0,1}) | PAPER-DEFECT | — |
| 9 | Eq. (2) f1 | Σ ρ_i h_j x_ij | MATHEMATICAL_MODEL §5.1 | AS-WRITTEN | — |
| 10 | Eq. (3) f2 | standard deviation of loads, 1/n | MATHEMATICAL_MODEL §5.2 | AS-WRITTEN | D15 (PAPER-DERIVED) |
| 11 | Eq. (4) f3 | Σ_ij x_ij ‖max(0, d_j − s_i)‖₁ (per assignment); the meaning of s_i is not stated (the defining sentence is garbled) | MATHEMATICAL_MODEL §5.3 (aggregate team skill capacity; s_ik = additive capacity, not a percentage) | DEVIATION | D1 — **APPROVED WITH CHANGES 2026-11-16**; paper text in `audit/PAPER_PATCH_D1.md` |
| 12 | Eq. (5) f4 | staffing shortfall + λ·capacity overflow (absolute units) | MATHEMATICAL_MODEL §5.4 (dimensionless, λ on overflow, λ = 1.0, tolerance) | DEVIATION | D2 |
| 13 | Objective O4 prose | f4 also covers over-staffing and fatigue; "to guide towards feasibility in the penalty-based solvers, and to audit solutions in the constraint-aware solvers" | MATHEMATICAL_MODEL §5.4, §6 (over-staffing allowed, fatigue not modelled; f4 used as penalty and audit) | DEVIATION (prose describes terms the equation does not contain) | D2, D4 |
| 14 | Constraint block | capacity; availability; Σ x_ij ≥ r_min | MATHEMATICAL_MODEL §4 (C1–C4, r_j) | AS-WRITTEN (r_min is a typo for r_j) | — |
| 15 | Constraint handling | hard in exact solvers, penalised via f4 in heuristic/metaheuristic solvers ("like-for-like comparison of feasible-region handling") | ALGORITHM_DESIGN §1.2, §3–5; PARETO_METRICS §3, §8 (infeasible solutions never enter fronts; feasibility rate reported) | DEVIATION (paper lets infeasible solutions appear with f4 > 0) | D4 |
| 16 | Eq. (7), dominance | minimise (f1,f2,f3,f4); dominance over k = 1..4 | MATHEMATICAL_MODEL §6–7; PARETO_METRICS | DEVIATION | D4 |
| 17 | NP-hardness sketch | reduction to GAP with h_j = 1, single objective | MATHEMATICAL_MODEL §9 (PARTITION and 3-PARTITION reductions) | PAPER-DEFECT (the h_j = 1 special case is a bipartite b-matching, polynomial) | — (author edits the paper) |
| 18 | "exponentially many Pareto points" | asserted without reference | not carried over | PAPER-DEFECT (unsupported claim) | — |

## C. Architecture (Section 4)

| # | Paper clause | Documentation | Relation | Decision |
|---|---|---|---|---|
| 19 | Layer 1 Instance Generator | `instance/` (BENCHMARK_DESIGN §4) | AS-WRITTEN | D20 |
| 20 | Layer 2 Solver Adapter, `solve(I, B) → ParetoSet` | `SolverAdapter.run(instance, budget_s, seed) → SolverResult` (SYSTEM_ARCHITECTURE §5) | EXTENDED (seed argument; result is a superset of a Pareto set) | D21 |
| 21 | Layer 3 Execution Manager (wall-clock/evaluation budgets, telemetry) | `benchmark/runner.py` + `SolverAdapter.run` (SYSTEM_ARCHITECTURE §5) | EXTENDED | D6, D21 |
| 22 | Layer 4 Metrics Engine | `metrics/` | AS-WRITTEN | D4, D7 |
| 23 | Layer 5 Statistical analysis / reporting | `stats/`, `reporting/` | AS-WRITTEN | D19 |
| 24 | Figure 1 | architecture picture (contains typo "MLP"; "report" arrow back to the generator) | PAPER-DEFECT (typo) / OUT-OF-SCOPE (arrow is illustrative) | — |
| 25 | Design principles (instance reproducibility, indicator neutrality) | REPRODUCIBILITY; PARETO_METRICS (indicators computed on rescored vectors only) | AS-WRITTEN | — |

## D. Solvers (Table 2, Eq. 8)

| # | Paper clause | Documentation | Relation | Decision |
|---|---|---|---|---|
| 26 | Augmented ε-constraint (AUGMECON): f1 minimised; f2, f3, f4 constrained on a discretised grid; δ ≤ 1 | MATHEMATICAL_MODEL §8.1, §8.3; ALGORITHM_DESIGN §6 | DEVIATION/EXTENDED (f2 as MAD proxy; f4 not gridded because ≡ 0 on 𝒳; 7-point grid; f1 scaled by its payoff range) | D3, D4, D17 |
| 27 | Table 2: MILP+ε "Branch-and-bound …; Optimal / proven bound" | ALGORITHM_DESIGN §6; RESEARCH_SPECIFICATION §5 (guarantee "optimal for the proxy model only") | DEVIATION (claim wording restricted) | D3 |
| 28 | Table 2: CP model, "lexicographic objective ordering" | ALGORITHM_DESIGN §7 | AS-WRITTEN (mechanism); EXTENDED (6 orderings × 3 stages, quantization) | D11 (paper-derived), D17 |
| 29 | Table 2: Greedy-Cost (cheapest-feasible-worker-first) | ALGORITHM_DESIGN §3 | EXTENDED | D16 |
| 30 | Table 2: List-Balance (priority-rule list scheduling minimising running workload variance) | ALGORITHM_DESIGN §4 | EXTENDED | D16 |
| 31 | Table 2: NSGA-II | ALGORITHM_DESIGN §5.3 | AS-WRITTEN (mechanism) | D6, D10, D16 |
| 32 | Table 2: NSGA-III (reference-point-based) | ALGORITHM_DESIGN §5.4 | AS-WRITTEN (mechanism) | D6, D10, D16 |
| 33 | Table 2: MOEA/D (Tchebycheff decomposition) | ALGORITHM_DESIGN §5.5 | AS-WRITTEN (mechanism); EXTENDED (custom implementation, N = 28) | D6, D13, D16 |
| 34 | Table 2: SA-GA hybrid (genetic operators with SA acceptance) | ALGORITHM_DESIGN §5.6 | EXTENDED (paper gives one line only) | D13, D16 |

## E. Indicators and reference set (Section 5)

| # | Paper clause | Documentation | Relation | Decision |
|---|---|---|---|---|
| 35 | HV, Eq. (9): reference point dominated by all points; normalised by payoff-table bounds | PARETO_METRICS §2, §4 (reference-front ideal/nadir; r = 1.1; relative HV) | DEVIATION (payoff tables do not exist for the 5 large instances) | D7 |
| 36 | IGD⁺, Eq. (10) | PARETO_METRICS §5 | AS-WRITTEN | D4 (dimension) |
| 37 | Additive ε, Eq. (11), k ≤ 4 | PARETO_METRICS §6 (k ≤ 3) | DEVIATION | D4 |
| 38 | Spread, Eq. (12) | PARETO_METRICS §7 | EXTENDED (3-D ordering unspecified in the paper) | D9 |
| 39 | Reference set = non-dominated union of all solvers' runs (Algorithm 1 steps 3–4) | PARETO_METRICS §3 | AS-WRITTEN (per instance) | D8 (PAPER-DERIVED) |
| 40 | Feasibility rate and runtime reported | BENCHMARK_DESIGN §9 | AS-WRITTEN | — |

## F. Experimental protocol and statistics

| # | Paper clause | Documentation | Relation | Decision |
|---|---|---|---|---|
| 41 | Algorithm 1 (generate, test feasibility, run solvers with budget, union reference, indicators, aggregate, Friedman/Nemenyi; its input line is garbled) | BENCHMARK_DESIGN §1, §4; STATISTICAL_ANALYSIS | AS-WRITTEN | — |
| 42 | 3 random seeds, results averaged across seeds | BENCHMARK_DESIGN §5, §9 | AS-WRITTEN | D21 (seed values) |
| 43 | Exact: "3,600 s per ε-constraint grid point" and "full 3,600 s budget" | BENCHMARK_DESIGN §2, §6 (shared budget) | DEVIATION (paper is self-contradictory) | D5 |
| 44 | Metaheuristics: population 100, 300 generations, SBX p_c = 0.9, PM p_m = 1/L | BENCHMARK_DESIGN §2; ALGORITHM_DESIGN §5 (30,000 evaluations = 100 × 300) | AS-WRITTEN for NSGA-II/III, SA-GA; DEVIATION for MOEA/D (28 sub-problems vs population 100) | D6 |
| 45 | "Equal wall-clock budget of 600 s on medium/large instances" | BENCHMARK_DESIGN §6 (cap applies to all regimes) | EXTENDED | D6, D21 |
| 46 | Hardware 16-core/64 GB, "single-threaded per solver run" | REPRODUCIBILITY §5; D14 policy; HiGHS thread caveat | EXTENDED/DEVIATION (SciPy's MILP interface offers no thread option) | D14, D18 |
| 47 | Friedman, Eq. (13) as printed (typo, no tie handling) | STATISTICAL_ANALYSIS §4 | PAPER-DEFECT corrected; tie correction added | D19 |
| 48 | Nemenyi CD, Eq. (14), α = 0.05 | STATISTICAL_ANALYSIS §5 | AS-WRITTEN | — |
| 49 | Ranks by HV over 15 instances; worst rank for unfinished exact runs; Table 4 footnote "only the 10 instances … were ranked" | STATISTICAL_ANALYSIS §3, §6 | DEVIATION/EXTENDED (paper contradictory) | D12 |
| 50 | Sensitivity analyses, supplementary tests | STATISTICAL_ANALYSIS §6–7 | EXTENDED (not in the paper) | D19 |

## G. Results, discussion, threats

| # | Paper clause | Documentation | Relation |
|---|---|---|---|
| 51 | Tables 3–4, Figures 2–5, abstract numbers | not reused anywhere; regenerated by `report` (BENCHMARK_DESIGN §13); no code in the original repository can produce them | OUT-OF-SCOPE for reuse; the paper must be updated from `stats_summary.json` |
| 52 | Claims (NSGA-III +6.1 % HV vs NSGA-II, reduced runtime variance, exact best on small instances, …) | RESEARCH_SPECIFICATION §6 (treated as hypotheses); STATISTICAL_ANALYSIS §8 (formulas) | EXTENDED |
| 53 | Reported χ² = 41.7, CD = 2.02, mean ranks summing to 34.4 | STATISTICAL_ANALYSIS §3 invariants; recomputed values in the earlier validation report | PAPER-DEFECT |
| 54 | Threats to validity: IGD⁺/ε depend on the empirical union of runs | PARETO_METRICS §3; REPRODUCIBILITY §11 | AS-WRITTEN |
| 55 | Reference list (refs 4, 13, 14 wrong titles/authors; refs 7 and 10 unverified; ref 15 uncited) | RESEARCH_SPECIFICATION §8 | OUT-OF-SCOPE (author task) |

## H. Summary counts (computed from the tables above by script; primary relation = the first relation named in each row)
55 clauses traced: **22 AS-WRITTEN**, **11 EXTENDED**, **12 DEVIATION**, **8 PAPER-DEFECT**, **2 OUT-OF-SCOPE** (7 rows carry a second relation, e.g. "AS-WRITTEN for NSGA-II, DEVIATION for MOEA/D"). Every DEVIATION and every EXTENDED item that affects methodology is tied to a PENDING decision in `DECISION_REGISTER.md`; PAPER-DEFECT items are corrections the **author** must make in `BenchZero.docx` (list in `RESEARCH_SPECIFICATION.md` §8).
