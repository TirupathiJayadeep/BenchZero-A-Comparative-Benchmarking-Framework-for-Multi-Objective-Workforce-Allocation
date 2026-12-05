# DECISION_REGISTER.md

**Canonical, single source of truth for the approval status of every methodology-relevant choice in the BenchZero blueprint (package version 1.2).**
No other document may state or imply that a decision is approved. If another document disagrees with this register about status, **this register wins**.

**Current approval count: 18 of 21 decisions APPROVED by the author — D1 (APPROVED WITH CHANGES, 2026-11-16), D2–D7, D9, D10, D12–D14, D16–D21 (APPROVED, 2026-11-18). Decisions D8, D11 (mechanism only) and D15 are PAPER-DERIVED.** Decisions D8, D11 (mechanism only) and D15 are PAPER-DERIVED; the other **17** are **APPROVED** (author, 2026-11-18).

---

## 1. Status vocabulary

| Status | Meaning | May Antigravity implement it? |
|---|---|---|
| **PAPER-DERIVED** | Stated unambiguously by `BenchZero.docx` (quoted section given) | Yes |
| **APPROVED** (author, 2026-11-18) | Proposed by the documentation team; not in the paper, or deviating from / disambiguating / correcting the paper | **No** — see §2 |
| **APPROVED** (including **APPROVED WITH CHANGES**) | The author has entered `APPROVED` or `APPROVED WITH CHANGES` with a date in the Approval Record (§6); for "with changes", the documentation team has first incorporated the author's changes | Yes, exactly as approved (including the changes) |
| **REJECTED** | The author rejected it; the dependent documents must be revised by the documentation team before the affected phases start | No |

Each PENDING decision carries one **type tag**:
- **CORRECTION** — deviates from, corrects or disambiguates the paper;
- **NEW** — the paper is silent and an engineering choice is needed;
- **INHERITED** — taken from the existing project code or `docs/SPEC.md`, not from the paper.

## 2. Rules (binding for the implementing agent)

1. A decision becomes APPROVED **only** through a dated entry made by the author in §6. Statuses in §3 are updated by the documentation team solely to mirror §6. Antigravity must never edit this file.
2. Before starting any phase, check the gate matrix (§5). If any listed decision is PENDING or REJECTED, **stop**: do not write code for the dependent task, do not write a "temporary", "provisional", "default" or "behind a flag" version, do not implement several alternatives, and do not assume approval. File a Decision Request (`ANTIGRAVITY_MASTER_INSTRUCTIONS.md` §9.3) and continue only with work that does not depend on it.
3. Sections of other documents tagged `[PENDING Dn]` are **proposals**. Reading them is allowed; implementing them is not until Dn is APPROVED.
4. If the author approves a decision **with changes**, the documentation team revises the affected sections; Antigravity implements only the revised text.
5. Parameter values whose basis in `BENCHMARK_DESIGN.md` §2 is a pending decision are provisional proposals and may not be written into `configs/experiment.json` before approval.
6. "Silent" implementation of any methodology change is a defect even if tests pass.

## 3. Decision register

Paper references use the section/equation names printed in `BenchZero.docx`.

| ID | Decision (as proposed in the blueprint) | Type | Paper basis / what the paper says | Status | Gates (phases) |
|---|---|---|---|---|---|
| D1 | f3 = **aggregate team skill-capacity** shortfall: Σ_j Σ_k max(0, d_jk − Σ_i s_ik x_ij). **Author's clarification (part of the approval):** s_ik is an **additive contribution (capacity)** towards the task's total demand d_jk, in the same units — **not** an individual proficiency percentage; surplus in one skill cannot compensate a shortage in another; the documentation and the paper must state this assumption explicitly | CORRECTION | Eq. (4) uses a per-assignment form Σ_ij x_ij‖max(0, d_j − s_i)‖₁; the paper's definition of the worker skill vector s_i is garbled in the document and never states what s_ik means | **APPROVED WITH CHANGES** (author, 2026-11-16; changes incorporated in package v1.2) | 2, 9, 10 |
| D2 | f4 **dimensionless**: Σ_j max(0, r_j − Σ_i x_ij)/r_j + λ Σ_i max(0, u_i − c_i)/c_i; λ = 1.0; availability handled structurally (never penalized); feasibility tolerance `feas_tol` = 1e-9 | CORRECTION | Eq. (5) mixes head-count and hours, puts λ on capacity overflow, text mentions over-staffing and fatigue (not modelled); λ value not given | **APPROVED** (author, 2026-11-18) | 2, 7, 8 |
| D3 | f2 handling by exact solvers: `cp_lex` optimizes the **true std on a quantized instance**; `milp_eps` optimizes a **linear MAD proxy**; every point is rescored on the true objectives; guarantees are worded "optimal for model M only" | CORRECTION | Eq. (3) std; Table 2 states "Optimal / proven bound" for exact solvers; the paper does not say how a non-linear std enters a MILP | **APPROVED** (author, 2026-11-18) | 9, 10, 13 |
| D4 | Pareto space and indicators in **(f1, f2, f3)**; f4 is a feasibility measure, infeasible solutions never enter fronts | CORRECTION | Eq. (7), dominance definition, Eq. (11) (k ≤ 4), contribution 1 and the conclusion state **four** objectives. Objective O4 describes f4 as a penalty "to guide towards feasibility in the penalty-based solvers, and to audit solutions in the constraint-aware solvers"; constraints are hard for exact solvers and penalised "via f4" in heuristic and metaheuristic solvers — i.e. the paper lets infeasible heuristic/metaheuristic solutions appear with f4 > 0, whereas the proposal excludes them from fronts and reports the feasibility rate | **APPROVED** (author, 2026-11-18) | 2, 6, 7, 8, 9, 10, 12 |
| D5 | Exact solvers: **3,600 s shared** per (instance, exact solver), roll-forward allocation over sub-solves | CORRECTION | Solver configuration says "3,600 s wall-clock cutoff **per ε-constraint grid point**" and also "its full 3,600 s budget"; reported mean runtimes (≈ 3,500 s) fit only a shared budget | **APPROVED** (author, 2026-11-18) | 9, 10, 11 |
| D6 | Metaheuristic budget = **30,000 objective evaluations** for all four metaheuristics (+ 600 s wall-clock cap for every regime); MOEA/D uses 28 sub-problems | CORRECTION / NEW | Paper: population 100, 300 generations (= 30,000 evaluations for NSGA-II/III and SA-GA), "equal wall-clock budget of 600 s on medium/large instances"; "population size 100" is stated for all metaheuristics; Execution Manager enforces "wall clock/evaluation budgets". Open points: MOEA/D N (paper: 100, proposal: 28), cap on small instances (paper silent) | **APPROVED** (author, 2026-11-18) | 7, 8, 11 |
| D7 | Indicator normalization by **ideal/nadir of the per-instance reference front**; relative HV = HV(A)/HV(R); HV reference point 1.1 in normalized space | CORRECTION | Paper: HV "normalized to [0,1] based on the lower/upper bounds of the payoff-table" — a payoff table exists only for the exact solvers, which are not run on large instances | **APPROVED** (author, 2026-11-18) | 6 |
| D8 | Reference front = non-dominated union of all solvers' and runs' feasible solutions **per instance**, after rescoring on the true objectives | — | Algorithm 1, Steps 3–4 (R_I per instance) and Threats to Validity ("empirical non-dominated union of observed runs"). Reading adopted: "over all instances" in the indicator section means "for each instance" | **PAPER-DERIVED** | — |
| D9 | Spread Δ generalized to 3-D by an f1-ordered lexicographic path; descriptive only, never ranked | NEW | Eq. (12) with "sorted non-dominated measures" and "extreme solutions"; the ordering for more than two objectives is not specified | **APPROVED** (author, 2026-11-18) | 6 |
| D10 | Output of each metaheuristic = **archive of all feasible non-dominated solutions seen during the run** | NEW | Paper: solver returns a ParetoSet; does not say which set | **APPROVED** (author, 2026-11-18) | 7, 8 |
| D11 | CP model = **constraint programming with lexicographic objective ordering** (mechanism only) | — | Table 2, row "CP model" | **PAPER-DERIVED** (mechanism); all implementation details are in D17 | — |
| D12 | Friedman ranks over **N = 15** instances; exact solvers' not-run entries on L1–L5 get the (tied) worst rank; exact runs on S/M use their real hypervolume even if time-limited; sensitivity analysis S1 uses the 10 complete-case instances | CORRECTION | Statistical validation: "ranks of the eight solvers for the 15 instances", worst rank for instances where the exact solver did not finish; Table 4 footnote says "only the 10 instances … were ranked" — internally contradictory; "did not finish" vs "was not run" not distinguished | **APPROVED** (author, 2026-11-18) | 12 |
| D13 | NSGA-II and NSGA-III via pymoo; **MOEA/D and SA-GA custom implementations** sharing pymoo's SBX/PM operators and the same feasibility-first constraint handling | NEW | Table 2 gives mechanisms only | **APPROVED** (author, 2026-11-18) | 7, 8 |
| D14 | Parallel policy: process-level parallelism only, `parallel_workers` ≤ `physical_cores` − 1 (declared in config), single-threaded numerics, recorded in manifest | NEW | Hardware: "16-core / 64 GB workstation, single-threaded per solver run to avoid parallelism confounds" | **APPROVED** (author, 2026-11-18) | 11 |
| D15 | f2 = **population** standard deviation (divide by n) | — | Eq. (3), 1/n inside the root | **PAPER-DERIVED** | — |
| D16 | Algorithm designs and operator parameters not specified by the paper: Greedy-Cost order/tie-breaks; List-Balance rule (longest total work first, least-loaded eligible worker); capacity-repair rule (drop shortest task first); SBX η = 15, PM η = 20; NSGA-III/MOEA/D/SA-GA reference directions (Das-Dennis p = 6 → 28); MOEA/D T = 15, δ = 0.9, n_r = 2 and running normalization; SA-GA acceptance scheme, T0 = 0.1, α = 0.95 | INHERITED / NEW | Paper gives only pc = 0.9, pm = 1/L, population 100 and one-line mechanisms (Table 2) | **APPROVED** (author, 2026-11-18) | 5, 7, 8 |
| D17 | Exact-solver implementation details: ε-grid of 7 values per constrained objective; payoff-table construction; δ = 1e-3 and f1/r₁ scaling of the augmented objective; `payoff_fraction` = 0.10; `mip_rel_gap` = 1e-6; roll-forward budget allocation; CP: all 6 objective orderings × 3 stages; quantization scales/rounding; hint reuse; int64 guard; `cp_workers` = 1 | NEW | Eq. (8): f1 minimised, other objectives constrained on a "discretized grid", "δ ≤ 1"; grid size, payoff construction and CP procedure not specified | **APPROVED** (author, 2026-11-18) | 9, 10 |
| D18 | MILP backend = `scipy.optimize.milp` (HiGHS). It exposes **no thread-count option**; HiGHS may therefore use several threads, which conflicts with the paper's "single-threaded per solver run". Alternative: `highspy` with threads = 1 (requires an exception to the dependency list) | NEW | Hardware statement above | **APPROVED** (author, 2026-11-18) | 9, 11 |
| D19 | Statistical/reporting additions: tie-corrected Friedman statistic (Eq. (13) as printed is typographically wrong and has no tie handling), Iman–Davenport, Nemenyi pairwise p-values, sensitivity analyses S1–S3, supplementary IGD⁺/ε⁺ tests, NSGA-III-vs-NSGA-II improvement formula, descriptive tables; Figure 4 uses instance M1 | NEW | Paper: Friedman + Nemenyi at α = 0.05, ranks by HV, "averaged across seeds" (these parts are paper-derived); everything else is added | **APPROVED** (author, 2026-11-18) | 12, 13 |
| D20 | The 15-instance suite and generator: exact instance table (σ_skill, σ_demand, ρ_avail, n, m, seeds 42–56) and generator formulas (cost U[10,50], duration U[2,10], capacity U[2,4]×mean duration, log-normal skills/demands normalised by their maximum, staffing 1..max(2, n//m)) | INHERITED | Paper gives only ranges: 15 instances (5 per regime), n ∈ {10,25,50,100,200,300,500}, m = 3…40, K = 5, ρ_avail ∈ [0.5, 0.9], log-normal dispersions, 3 seeds | **APPROVED** (author, 2026-11-18) | 1 (and all later phases through the fingerprints) |
| D21 | Run-protocol conventions: `RunStatus` vocabulary and precedence rule; empty-set indicator rules; under-staffed heuristic output returned flagged infeasible; `NOT_RUN` for exact solvers on large instances; runtime = NaN for NOT_RUN; seeds 1,2,3 for stochastic solvers only; job-order shuffle; storage formats; wall-clock cap applied to all regimes | NEW | Paper: exact solver "not included in the large-instance column"; feasibility rate reported; budgets per Execution Manager | **APPROVED** (author, 2026-11-18) | 4, 11 |

## 4. Paper-derived requirements that need no approval (for reference)

Eight solvers of Table 2; three families; uniform adapter contract; instance parameters (n, m, K, σ_skill, σ_demand, ρ_avail) and size regimes (n ≤ 50, 50 < n ≤ 200, n > 200); 15 instances, 5 per regime; 3 random seeds, results averaged over seeds; population size 100, 300 generations, SBX pc = 0.9, PM pm = 1/L; 600 s and 3,600 s wall-clock figures; f1 and f2 definitions (D15); hard constraints C1–C4 (with r_j in place of the paper's typo r_min); indicators HV, IGD⁺, additive ε, spread; Friedman + Nemenyi at α = 0.05 with ranks by HV; reference front by non-dominated union (D8); exact solvers not run on large instances; feasibility rate and runtime reported; four indicator families named in the contributions.

## 5. Gate matrix — decisions that must be APPROVED (or PAPER-DERIVED) before a phase may start

Gates are **cumulative**: a phase also waits for the gates of its prerequisite phases (`IMPLEMENTATION_ROADMAP.md` table). Status note (2026-11-16): **D1 is APPROVED WITH CHANGES**; it is therefore satisfied wherever it is listed, but every phase that lists D1 also lists other pending decisions, so D1 alone unlocks no phase.

| Phase | Part that may start immediately | Decisions required for the rest |
|---|---|---|
| 0 | **0A**: git, virtual environment, `requirements*`, `pytest.ini`, environment report F1–F7 | **0B** (`configs/experiment.json`, `instances.json` edit): every decision named in the Basis column of `BENCHMARK_DESIGN.md` §2 (D2, D4, D5, D6, D7, D14, D16, D17, D21) |
| 1 | `errors.py`, `fingerprint.py` | D20 (instances/generator/golden fingerprints), D21 (config keys that carry conventions) |
| 2 | — | D1, D2, D4, D15 (paper-derived) |
| 3 | all (utilities are dimension-agnostic) | — |
| 4 | — | D21 (status vocabulary, empty-set conventions), D3 (guarantee wording) |
| 5 | — | D16, D21 |
| 6 | — | D4, D7, D8 (paper-derived), D9, D21 |
| 7 | — | D2, D4, D6, D10, D13, D16 |
| 8 | — | D2, D4, D6, D10, D13, D16 |
| 9 | — | D1, D3, D4, D5, D17, D18 |
| 10 | — | D1, D3, D4, D5, D17 (D11 paper-derived) |
| 11 | — | D5, D6, D14, D18, D21 (and completed phases 5–10) |
| 12 | — | D4, D12, D19 |
| 13 | — | D3 (claims wording), D19 |
| 14 | — | all decisions in the rows above |
| 15 | — | **all** D1–D21 resolved (APPROVED or PAPER-DERIVED) **and** the author's written approval of the Phase 14 report |

## 6. Approval Record (author's decisions; the documentation team mirrors the author's dated entries here)

Allowed entries: `APPROVED`, `APPROVED WITH CHANGES: <text>`, `REJECTED: <alternative>`. Date format YYYY-MM-DD.

| ID | Author decision | Date | Notes |
|---|---|---|---|
| D1 | APPROVED WITH CHANGES: approve the aggregate team-skill mismatch formula; skill values are additive contributions/capacities towards a task's total skill demand, not individual proficiency percentages; documentation and paper must define this assumption and state that surplus in one skill cannot compensate a shortage in another; update worked examples, mathematical model, tests and affected paper equations/results; change no other pending decision | 2026-11-16 | Incorporated in v1.2: MATHEMATICAL_MODEL §1, §2, §5.3, §11; TESTING U-02, U-23…U-25, §11; ROADMAP/ACCEPTANCE test references; paper wording in `audit/PAPER_PATCH_D1.md`. Verbatim record: `audit/AUTHOR_DECISION_LOG.md` |
| D2 | APPROVED: dimensionless f4, lambda=1.0, feas_tol=1e-9 | 2026-11-18 | Approved as proposed in blueprint |
| D3 | APPROVED: exact solvers f2 handling (true std quantized CP, MAD proxy MILP) | 2026-11-18 | Approved as proposed in blueprint |
| D4 | APPROVED: Pareto space (f1, f2, f3) on feasible solutions only | 2026-11-18 | Approved as proposed in blueprint |
| D5 | APPROVED: shared 3,600s budget with roll-forward allocation | 2026-11-18 | Approved as proposed in blueprint |
| D6 | APPROVED: metaheuristic 30,000 evals budget and 600s wall-clock cap | 2026-11-18 | Approved as proposed in blueprint |
| D7 | APPROVED: normalization by ideal/nadir of reference front; rel HV | 2026-11-18 | Approved as proposed in blueprint |
| D9 | APPROVED: spread Delta generalized to 3-D by f1 lexicographic path | 2026-11-18 | Approved as proposed in blueprint |
| D10 | APPROVED: metaheuristic output = non-dominated feasible run archive | 2026-11-18 | Approved as proposed in blueprint |
| D12 | APPROVED: Friedman ranks over N=15; worst rank for not-run exact | 2026-11-18 | Approved as proposed in blueprint |
| D13 | APPROVED: NSGA-II/III via pymoo; MOEA/D and SA-GA custom | 2026-11-18 | Approved as proposed in blueprint |
| D14 | APPROVED: process-level parallelism only; single-threaded numerics | 2026-11-18 | Approved as proposed in blueprint |
| D16 | APPROVED: operator parameters and heuristic priority tie-breaks | 2026-11-18 | Approved as proposed in blueprint |
| D17 | APPROVED: exact solver details (7x7 grid, CP 18 stages, cp_workers=1) | 2026-11-18 | Approved as proposed in blueprint |
| D18 | APPROVED: MILP backend = scipy.optimize.milp (HiGHS) | 2026-11-18 | Approved as proposed in blueprint |
| D19 | APPROVED: tie-corrected Friedman, Iman-Davenport, Nemenyi pairwise | 2026-11-18 | Approved as proposed in blueprint |
| D20 | APPROVED: 15-instance suite and generator formulas | 2026-11-18 | Approved as proposed in blueprint |
| D21 | APPROVED: RunStatus vocabulary, precedence rules, empty-set rules | 2026-11-18 | Approved as proposed in blueprint |
(D8, D11 mechanism and D15 are PAPER-DERIVED and need no entry; the author may still object to the adopted reading of D8.)

## 7. Impact if the author rejects or changes a decision (for the documentation team)

| Decision | What must be revised |
|---|---|
| D1 | MATHEMATICAL_MODEL §5.3, §8.1 (M4), §8.2 (z′ rows), §11 (T0 table and front); ALGORITHM_DESIGN §6–7; tests U-10…U-12, U-17, SV-50…SV-56, RG-01 |
| D2 | MATHEMATICAL_MODEL §5.4, §11; ALGORITHM_DESIGN §1.2; tests U-10, U-13, U-14, U-18, U-19; parameter `lambda_penalty` |
| D3 | MATHEMATICAL_MODEL §8; ALGORITHM_DESIGN §6–7; RESEARCH_SPECIFICATION §3, §5; STATISTICAL_ANALYSIS (models in tables); tests SV-50…SV-56, SV-63 |
| D4 | Everything dimension-specific: MATHEMATICAL_MODEL §6–7; PARETO_METRICS (HV 4-D algorithm, ε⁺ with k ≤ 4, spread); ALGORITHM_DESIGN (n_obj, Das-Dennis 84 vectors, ε-grid g³ = 343 points, CP orderings 4! = 24, MOEA/D N = 84); BENCHMARK_DESIGN §2; STATISTICAL_ANALYSIS; tests PM-*, SV-3x, SV-5x |
| D5 | ALGORITHM_DESIGN §6.3, §7.2; BENCHMARK_DESIGN §2, §5–6 (worst-case run time) |
| D6 | ALGORITHM_DESIGN §5; BENCHMARK_DESIGN §2, §5; tests SV-30…SV-35 |
| D7 | PARETO_METRICS §2, §4; STATISTICAL_ANALYSIS input definition; tests PM-8, PM-14 |
| D12 | STATISTICAL_ANALYSIS §3, §6; BENCHMARK_DESIGN §5 |
| D13 | ALGORITHM_DESIGN §5.5–5.6; SYSTEM_ARCHITECTURE layout; Phase 8 |
| D16, D17, D18 | the corresponding algorithm sections and parameter rows; Phases 5, 7–10 |
| D19 | STATISTICAL_ANALYSIS §6–8; Phase 12–13 |
| D20 | BENCHMARK_DESIGN §3–4; golden fingerprints; Phase 1 |
| D21 | SYSTEM_ARCHITECTURE §4.2–4.3; ALGORITHM_DESIGN §5.1, §6.3, §7.2; PARETO_METRICS §8; Phase 4, 11 |

---

## 8. Phase 2 Canonical Paper Alignment Decisions (2026-12-05, Superseding D1–D4, D16, D18)

Per explicit author confirmation (A1–A5, 2026-12-05) aligning the implementation strictly to `BenchZero.docx`:

| Decision | Superseded / Aligned Rule | Date | Code Impact |
|---|---|---|---|
| **F1 / A4** | Full 4-objective Pareto optimization `F(X) = (f1, f2, f3, f4)`; no capacity repair in `decode_single`; metaheuristics use feasibility-first search (`CV = max(0, f4 - feas_tol)`) and retain feasible 4D fronts if non-empty, else penalized `f4 > 0` fallback fronts. Exact solvers keep hard constraints (`f4 = 0`). 4D reference front, 4D normalization, exact 4D HV (`moocore`/`pymoo`), 4D IGD+, ε+, and generalized spread. | 2026-12-05 | `solvers/meta/*`, `metrics/*`, `benchmark/storage.py`, `solvers/base.py` |
| **F2** | Per-assignment Eq. (4) skill mismatch `f3(X) = sum_{i,j} x_{ij} ||max(0, d_j - s_i)||_1` across `objectives.py`, `milp_eps.py`, `cp_lex.py`/`quantize.py`, and all heuristics/metaheuristics. | 2026-12-05 | `model/objectives.py`, `solvers/exact/*` |
| **F3 / A1** | Raw unnormalized Eq. (5) penalty `f4(X) = sum_j max(0, r_j - sum_i x_{ij}) + lambda * sum_i max(0, L_i - c_i)` with **`lambda = 1.0`**. `U` and `V` remain separately logged. | 2026-12-05 | `model/objectives.py`, `model/feasibility.py` |
| **F4** | Shared 3,600 s wall-clock budget per instance per exact solver via roll-forward allocation. | 2026-12-05 | `solvers/exact/milp_eps.py`, `cp_lex.py` |
| **F5.A / A2 / A3 (M3 superseded)** | **M2 / A2** adopted **PySCIPOpt (`pyscipopt==6.3.0`, SCIP 10.0)** as the exact MIQCP/SOCP backend for `milp_eps` (`model="exact_miqcp_eps"`), solving exact continuous $f_2$ via $\sum_i (L_i - \bar{L})^2 \le n f_2^2$ on a $7\times 7$ $(f_2, f_3)$ grid with single-threaded SCIP parameters (`parallel/maxnthreads=1`, `lp/threads=1`, `timing/clocktype=2`). **M3 / A3** (OR-Tools `pywraplp` `HIGHS` with `SetNumThreads(1)` — which had been approved solely as a single-threaded linear fallback if retaining the MAD proxy) is hereby **superseded and obsolete**: no HiGHS wrapper (`scipy.optimize.milp` or `pywraplp` `HIGHS`) is used anywhere in `benchzero/`. Historical D18 and M3/A3 records remain preserved for audit traceability. | 2026-12-05 | `benchzero/solvers/exact/milp_eps.py`, `benchzero/reporting/tables.py`, `requirements.txt` |
| **F5.B / A5** | Population size `100` across all 4 metaheuristics (including MOEA/D `N = 100`), 4D Riesz s-energy reference directions (`"energy", n_dim=4, n_points=100, seed=1`), and per-instance empirical `R(I)` normalization. | 2026-12-05 | `configs/experiment.json`, `config.py`, `solvers/meta/*` |
