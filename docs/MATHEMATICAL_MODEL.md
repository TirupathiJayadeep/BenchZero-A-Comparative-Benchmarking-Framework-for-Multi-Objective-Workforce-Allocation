# MATHEMATICAL_MODEL.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Single source of truth for every formula used by code, tests, metrics and the paper. If any other document disagrees with this one, **this document wins** (report the conflict; do not silently choose).
Decision IDs refer to `DECISION_REGISTER.md`. Paper-derived items: f1 (Eq. 2), f2 (Eq. 3, D15), constraints C1–C4 (the paper's `r_min` is a typo for r_j). **Approved:** f3 (D1, approved with changes on 2026-11-16 — see the semantics in §5.3). **Proposals awaiting approval:** f4 (D2), Pareto space (D4), exact-solver models (D3, D17, D18).

---

## 1. Notation

| Symbol | Meaning | Domain / units |
|---|---|---|
| W = {1..n} | workers | n ≥ 1 |
| T = {1..m} | tasks | m ≥ 1 |
| {1..K} | skill dimensions | K ≥ 1 |
| ρ_i | hourly cost of worker i | > 0, currency/hour |
| c_i | capacity (max total hours) of worker i | > 0, hours |
| s_ik | **additive skill contribution (capacity)** of worker i towards skill k, in the same units as d_jk — *not* a proficiency percentage (§5.3) | ≥ 0 |
| A_ij | availability of worker i for task j | {0, 1} |
| d_jk | total demand of task j in skill k, in the same units as s_ik | ≥ 0 |
| h_j | duration of task j | > 0, hours |
| r_j | minimum number of workers for task j | integer ≥ 1 |
| x_ij | assignment variable | {0, 1} |
| L_i(X) | load of worker i = Σ_j h_j x_ij | hours |
| λ | f4 weight on capacity violation | > 0 (default 1.0, parameter `lambda_penalty`) |
| `feas_tol` | feasibility tolerance on f4 | 1e-9 |

Note: **c_i is capacity only; ρ_i is cost only** (the paper's draft used c_i for both — wrong).

## 2. Instance validity rules (checked by `WAPInstance.validate()`, raise `InstanceValidationError`)

1. Array shapes: cost (n,), capacity (n,), skills (n,K), availability (n,m) bool, demand (m,K), duration (m,), staffing (m,) int.
2. All values finite; cost > 0; capacity > 0; duration > 0; staffing ≥ 1; skills ≥ 0 (no upper bound: s and d are capacities/demands in common units, §5.3); demand ≥ 0.
3. Necessary feasibility: for every task j, r_j ≤ Σ_i A_ij.
4. Arrays are made read-only (`arr.setflags(write=False)`) after construction.

## 3. Decision variable

X = [x_ij] ∈ {0,1}^{n×m}; x_ij = 1 iff worker i is assigned to task j. Solver code stores X as a NumPy array of dtype `bool` (shape (n, m)); objective code converts to float64 internally.

## 4. Constraints (hard feasible set 𝒳) — PAPER-DERIVED (constraint block of Section 3)

- **C1 capacity:** Σ_j h_j x_ij ≤ c_i  ∀ i ∈ W
- **C2 availability:** x_ij = 0 whenever A_ij = 0
- **C3 staffing:** Σ_i x_ij ≥ r_j  ∀ j ∈ T (no upper bound: over-staffing is allowed)
- **C4 integrality:** x_ij ∈ {0,1}

𝒳 = {X : C1–C4}. A matrix violating C2 or C4 is a **structural error** (a programming bug, not a "bad solution"): `check_structure` raises `StructuralViolationError`. C1 and C3 violations are **soft** for penalty-based solvers (measured by f4) and **hard** for exact solvers.

## 5. Objectives (all minimized)

### 5.1 f1 — total labour cost (linear) — PAPER-DERIVED (Eq. 2)
f1(X) = Σ_i Σ_j ρ_i h_j x_ij

### 5.2 f2 — workload imbalance — PAPER-DERIVED (Eq. 3, D15)
L̄(X) = (1/n) Σ_i L_i(X);  f2(X) = sqrt( (1/n) Σ_i (L_i(X) − L̄(X))² )   (population std, `np.std(loads, ddof=0)`).
Properties: f2 ≥ 0; f2 is a convex function of the load vector L; f2² = (1/n)Σ L_i² − L̄².

### 5.3 f3 — skill mismatch, aggregate team skill capacity **[D1 APPROVED WITH CHANGES by the author, 2026-11-16 — replaces the paper's Eq. 4]**
Skill contribution of worker i to skill k: s_ik ≥ 0. Demand of task j in skill k: d_jk ≥ 0. Both are expressed in the **same units of skill capacity**. Supply of skill k to task j: S_jk(X) = Σ_i s_ik x_ij.
**f3(X) = Σ_j Σ_k max(0, d_jk − S_jk(X)).**

**Semantics of skill values (binding; this is the author's clarification attached to the approval of D1).**
1. s_ik is an **additive contribution (capacity)** that worker i brings towards the task's *total* demand d_jk in skill k. It is **not** an individual proficiency percentage or a success probability: s_ik = 0.6 means "contributes 0.6 units", not "60 % competent". Two workers with s = 0.6 therefore supply 1.2 units together.
2. The contributions of all workers assigned to a task **add up**: S_jk = Σ_i s_ik x_ij.
3. **No cross-skill compensation:** the shortfall is computed separately for every (task, skill) pair with max(0, ·); a surplus in one skill never reduces the shortfall in another skill.
4. **No credit for surplus:** supply above the demand earns nothing.
5. A worker's contribution is counted **in full for every task the worker is assigned to**; the resource limited across tasks is the worker's time (constraint C1), not skill capacity.
6. The model contains no synergy, diminishing-returns or team-size effects.
The paper must state items 1–4 explicitly (`audit/PAPER_PATCH_D1.md`). Instance data must provide s and d in common units; the model imposes no upper bound on s_ik (the generator of BENCHMARK_DESIGN §4, whose formulas D1 does not change and which remains subject to D20, happens to produce values in [0, 1] for both arrays).
Properties: f3 ≥ 0; piecewise-linear; non-increasing when a worker is added to a task; representable exactly in the MILP and CP models (M4 and the z′ rows, §8).

Worked examples (demand d = (1, 1) for two skills; values verified by an independent script):

| Team assigned to the task | Supply (S₁, S₂) | f3 | Reason |
|---|---|---|---|
| A = (1, 0) and B = (0, 1) | (1, 1) | **0** | two specialists jointly cover the demand |
| A = (1, 0) and A′ = (1, 0) | (2, 0) | **1** | skill 2 is uncovered; the surplus of 1 in skill 1 does **not** compensate (item 3) |
| C = (0.6, 0.6) alone | (0.6, 0.6) | **0.8** | 0.4 + 0.4 missing |
| C and C′ = (0.6, 0.6) | (1.2, 1.2) | **0** | contributions add up (item 2); surplus earns nothing (item 4) |
| C, C′ and a worker (0, 0) | (1.2, 1.2) | **0** | adding a worker never increases f3 |
| nobody | (0, 0) | **2** | whole demand missing |

### 5.4 f4 — constraint violation, dimensionless **[APPROVED D2 — replaces the paper's Eq. 5]**
Under-staffing:  U(X) = Σ_j max(0, r_j − Σ_i x_ij) / r_j
Overflow:        V(X) = Σ_i max(0, L_i(X) − c_i) / c_i
f4(X) = U(X) + λ V(X),  λ = `lambda_penalty` = 1.0.
Defined only for structurally valid X (C2, C4 hold).

**Lemma 1.** For structurally valid X and λ > 0: f4(X) = 0 ⇔ X ∈ 𝒳. (Each term is non-negative; f4 = 0 forces U = 0 ⇔ C3 and V = 0 ⇔ C1.) Numerically, X is **feasible iff f4(X) ≤ `feas_tol`**.

## 6. Pareto space **[APPROVED D4 — the paper states four objectives]**

The optimization/indicator objective vector is **F(X) = (f1, f2, f3)** on feasible X. Over 𝒳, f4 ≡ 0, so adding f4 as a coordinate would not change dominance relations and would only add a constant coordinate. f4 is used (i) as the constraint-violation measure inside penalty-based solvers, (ii) to audit feasibility, (iii) to report the feasibility rate.

Dominance (all minimized): a ≺ b ⇔ a_k ≤ b_k ∀k and a_k < b_k for some k (k ∈ {1,2,3}). **No tolerance** in dominance tests. Identical vectors do not dominate each other.
Pareto set of model M: P*(M) = {X ∈ 𝒳_M : no X' ∈ 𝒳_M with F(X') ≺ F(X)}.
Infeasible solutions are **never** part of any front, reference front or indicator input.

## 7. WAP statement **[APPROVED D4]**
min F(X) = (f1(X), f2(X), f3(X))  subject to C1–C4.

## 8. Exact formulations (what exact backends actually solve)

Every exact result is **always rescored** with §5 on the original continuous instance. Guarantees refer to the solved model M, never to the rescored values.

### 8.1 Model `milp_mad_proxy` (linear MILP; used by `milp_eps`) **[APPROVED D3, D17, D18]**

Proxy for f2 (proposal D3): MAD(X) = (1/n) Σ_i |L_i − L̄|.
**Proposition 1.** MAD ≤ f2 ≤ √n · MAD. (First: Cauchy–Schwarz/Jensen. Second: f2² = (1/n)Σ e_i² ≤ max|e_i| · MAD and max|e_i| ≤ Σ|e_i| = n·MAD.)
**Proposition 2 (proxy ≠ true).** Minimizing MAD does not minimize f2. Counterexample (same total load 12, n = 6): loads A = (2,2,2,2,0,4): MAD = 0.667, f2 = 1.155; loads B = (1,1,1,3,3,3): MAD = 1.000, f2 = 1.000. A is preferred by MAD, B by f2.
Hence MILP+ε points are Pareto-optimal for (f1, MAD, f3), **not** for (f1, f2, f3).

Variables: x_ij ∈ {0,1} (ub = 0 where A_ij = 0); d⁺_i, d⁻_i ≥ 0 (i ∈ W); z_jk ≥ 0 (j ∈ T, k ≤ K); slacks s₂, s₃ ≥ 0.
Constraints:
- (M1) Σ_j h_j x_ij ≤ c_i  ∀i
- (M2) Σ_i x_ij ≥ r_j  ∀j
- (M3) Σ_j h_j x_ij − (1/n) Σ_{i'} Σ_j h_j x_{i'j} − d⁺_i + d⁻_i = 0  ∀i
- (M4) z_jk + Σ_i s_ik x_ij ≥ d_jk  ∀j,k
- (M5) (1/n) Σ_i (d⁺_i + d⁻_i) + s₂ = ε₂
- (M6) Σ_{j,k} z_jk + s₃ = ε₃
Objective (augmented ε-constraint, AUGMECON form), with ranges r₁, r₂, r₃ from the payoff table (§8.3):
  min  (Σ_{i,j} ρ_i h_j x_ij)/r₁ − δ (s₂/r₂ + s₃/r₃),  δ = `eps_delta` = 1e-3.
Correctness: for fixed x, taking d⁺ = max(e,0), d⁻ = max(−e,0), z = max(0, d − supply) is feasible and minimal; M5/M6 therefore hold for x iff MAD(x) ≤ ε₂ and f3(x) ≤ ε₃ (slacks absorb the difference).

### 8.2 Model `cp_true_std_quantized` (integer CP; used by `cp_lex`) **[APPROVED D3, D17]**

Quantization (all rounding rules are **safe**: quantized-feasible ⇒ original-feasible):

| Quantity | Integer value | Rule |
|---|---|---|
| duration h_j | h'_j = ceil(100·h_j − 1e-9) | round UP (centi-hours) |
| capacity c_i | c'_i = floor(100·c_i + 1e-9) | round DOWN (centi-hours) |
| cost ρ_i | ρ'_i = round(100·ρ_i) | nearest (cents/hour) |
| skill s_ik | s'_ik = round(1000·s_ik) | nearest |
| demand d_jk | d'_jk = round(1000·d_jk) | nearest |
| staffing r_j, availability | unchanged | exact |

Quantization changes the instance slightly; the rounding error is recorded in result metadata (`max_abs_rounding_error` per quantity). Guarantees refer to the quantized instance.

Variables: x_ij ∈ {0,1}; L'_i = Σ_j h'_j x_ij ∈ [0, c'_i]; z'_jk ≥ 0.
Constraints: C1' L'_i ≤ c'_i; C2 availability (fixed to 0); C3 Σ_i x_ij ≥ r_j; z'_jk ≥ d'_jk − Σ_i s'_ik x_ij.
Integer objectives:
- f1' = Σ_{i,j} ρ'_i h'_j x_ij
- V' = n · Σ_i L'_i² − (Σ_i L'_i)²   (integer, ≥ 0). **f2' = sqrt(V')/n** (centi-hours). Since sqrt is monotone, minimizing V' ⇔ minimizing true std of the quantized loads. Squares are modelled with `AddMultiplicationEquality`.
- f3' = Σ_{j,k} z'_jk.
Domains must be given tight upper bounds: L'_i ≤ c'_i; Σ L' ≤ Σ c'; V' ≤ n · Σ_i c'_i².

### 8.3 ε-constraint payoff table and grid (for `milp_eps`) **[APPROVED D4, D17]**

Payoff solves: for k ∈ {1,2,3} solve min objective k alone (f2 ↦ MAD proxy) over the feasible set. Row k = (f1, MAD, f3) of the optimal solution (evaluated on the proxy model). ideal_k = payoff[k][k]; nadir_k = max_r payoff[r][k]; range r_k = nadir_k − ideal_k; **if r_k < 1e-9 set r_k = 1.0 and use a single grid value ε = ideal_k**.
Grid: g = `eps_grid_size` = 7; ε_k(t) = ideal_k + (t/(g−1))·(nadir_k − ideal_k), t = 0..g−1, for k ∈ {2,3} ⇒ g² = 49 subproblems (f4 is not gridded because it is identically 0 on 𝒳).

## 9. NP-hardness (statement and proof for the paper; corrects the draft)

**Decision problem WAP-D.** Given an instance and thresholds (B₁, B₂, B₃) ∈ ℚ³, does there exist X ∈ 𝒳 with f1 ≤ B₁, f2 ≤ B₂, f3 ≤ B₃?

**Theorem.** WAP-D is NP-complete, and strongly NP-hard.

*Membership in NP:* given X, check C1–C4 and the three inequalities in polynomial time.

*Hardness (reduction from PARTITION).* Given positive integers a₁..a_m with Σ a_j = 2S, build: n = 2 workers, ρ_i = 1, c_i = S; m tasks with h_j = a_j, r_j = 1; K = 1, s_i1 = 1, d_j1 = 0 (so f3 ≡ 0); all A_ij = 1; thresholds (B₁, B₂, B₃) = (2S, 0, 0).
(⇒) A partition into two subsets of sum S gives X with each task assigned once and loads (S, S): feasible, f1 = 2S, f2 = 0, f3 = 0.
(⇐) For any feasible X: C3 forces total load ≥ Σ h_j = 2S; C1 caps total load at 2S; hence every task is staffed exactly once and both loads equal S — a partition.
The construction is polynomial. ∎

*Strong hardness (reduction from 3-PARTITION).* Given 3k integers a_j with Σ a_j = kB, build n = k workers with c_i = B, tasks h_j = a_j, r_j = 1, same remaining data, thresholds (kB, 0, 0). The same load-counting argument forces every worker's load to equal B exactly; numbers are bounded polynomially in the input size (unary encoding). ∎

*Why the draft proof was wrong:* with h_j = 1 and one objective the problem is a bipartite b-matching (totally unimodular constraint matrix) and is **polynomial**. Task durations must stay general.

Consequence: computing the Pareto set is NP-hard. Do **not** claim "exponentially many Pareto points" without a cited result.

## 10. Numerical conventions (the feasibility tolerance is part of **[APPROVED D2]**)

| Item | Rule |
|---|---|
| Feasibility | f4 ≤ 1e-9 |
| Dominance | exact comparisons, no tolerance |
| Duplicate removal in fronts | two vectors are duplicates if `np.allclose(a, b, rtol=1e-9, atol=1e-12)`; keep the first |
| Division guards | ranges below 1e-12 are replaced by 1.0 in normalization |
| Float type | float64 everywhere |

## 11. Worked example T0 (mandatory unit-test oracle; values verified by an independent script) **[D1 is approved with changes (the clarification of §5.3 changes no number); the table is valid only if D2 is also approved as written; if the author changes D2 these expected values must be regenerated from the approved formulas by the documentation team, never by the implementer]**

Data: n = 3, m = 2, K = 2, ρ = (10, 20, 30), c = (8, 6, 6), h = (4, 2), r = (2, 1),
s = [[0.9, 0.1], [0.2, 0.8], [0.5, 0.5]] (skill **capacities**: worker 1 contributes 0.9 units of skill 1 and 0.1 units of skill 2, …), d = [[0.8, 0.6], [0.5, 0.5]] (total demands in the same units), A = all 1 except A[2][1] = 0 (worker 3 unavailable for task 2). λ = 1.

| X (rows = workers) | loads | f1 | f2 | f3 | f4 | feasible |
|---|---|---|---|---|---|---|
| [[1,1],[1,0],[0,0]] | (6,4,0) | 140 | 2.494438 | 0.4 | 0 | yes |
| [[1,1],[0,0],[0,0]] | (6,0,0) | 60 | 2.828427 | 0.9 | 0.5 | no (task 1 under-staffed: 1/2) |
| [[1,1],[1,1],[1,0]] | (6,6,4) | 300 | 0.942809 | 0 | 0 | yes |
| all zeros | (0,0,0) | 0 | 0 | 2.4 | 2.0 | no |
| first row of table with c = (5,6,6) | (6,4,0) | 140 | 2.494438 | 0.4 | 0.2 (V = 1/5) | no |
| same, λ = 2 | | | | | 0.4 | no |

Brute force over the 2⁵ availability-respecting matrices of T0 gives **12 feasible solutions and exactly 6 non-dominated vectors** (f1, f2, f3):
(140, 2.494438, 0.4), (160, 2.494438, 0.3), (180, 2.828427, 0), (200, 0.942809, 0.3), (220, 1.632993, 0), (300, 0.942809, 0).
(Tolerance for comparing floats in tests: 1e-6.)

f3 breakdown of the first row of the table (X = [[1,1],[1,0],[0,0]]): task 1 receives workers 1 and 2, supply = (0.9 + 0.2, 0.1 + 0.8) = (1.1, 0.9) ≥ demand (0.8, 0.6) → shortfall 0; task 2 receives worker 1 only, supply (0.9, 0.1) against demand (0.5, 0.5) → shortfall (0, 0.4) → 0.4. Total f3 = 0.4. (The superseded per-assignment form of the paper's Eq. (4) would give 1.5 for the same solution.)

---

## 12. Phase 2 Canonical 4D Alignment Addendum (2026-12-05)

Per Author Decisions **A1–A5** (superseding D1, D2, D3, D4, D16, D18):

1. **4D Objective Vector**: Optimization and Pareto evaluation operate natively on $F(X) = (f_1(X), f_2(X), f_3(X), f_4(X))$ (`n_obj = 4`). Metaheuristics retain feasible 4D fronts when non-empty and penalized $f_4 > 0$ fallback fronts otherwise; exact solvers enforce $C_1$–$C_4$ strictly ($f_4 = 0$).
2. **Per-assignment Skill Mismatch (Eq. 4)**:
   $$f_3(X) = \sum_{i \in W} \sum_{j \in T} x_{ij} \|\max(0, d_j - s_i)\|_1$$
   Implemented identically in `model/objectives.py`, `solvers/exact/milp_eps.py`, and `solvers/exact/quantize.py` (`m_prime`).
3. **Raw Unnormalized Constraint Penalty (Eq. 5, $\lambda = 1.0$)**:
   $$f_4(X) = \sum_{j \in T} \max\left(0, r_j - \sum_{i \in W} x_{ij}\right) + \lambda \sum_{i \in W} \max(0, L_i(X) - c_i)$$
4. **Canonical T0 Oracle Values (Eq. 4 & Eq. 5, $\lambda = 1.0$)**:
   - Row 1 (`[[1,1],[1,0],[0,0]]`): `F = (140.0, 2.494438, 1.5, 0.0)`, feasible.
   - Row 2 (`[[1,1],[0,0],[0,0]]`): `F = (60.0, 2.828427, 0.9, 1.0)`, infeasible ($U = 1, V = 0$).
   - Row 3 (`[[1,1],[1,1],[1,0]]`): `F = (300.0, 0.942809, 2.2, 0.0)`, feasible.
   - Row 4 (`zeros`): `F = (0.0, 0.0, 0.0, 3.0)`, infeasible ($U = 3$).
   - Row 5 (`[[1,1],[1,0],[0,0]]`, $c=(5,6,6)$, $\lambda=1$): `f4 = 1.0` ($V = 1\text{ h}$).
   - Row 6 (`same`, $\lambda=2$): `f4 = 2.0`.
5. **Exact MIQCP/SOCP Backend (`exact_miqcp_eps`)**: `milp_eps` uses single-threaded SCIP (`pyscipopt`, `parallel/maxnthreads=1`, `lp/threads=1`) minimizing exact continuous $f_2$ via the rotated SOC constraint $\sum_i (L_i - \bar{L})^2 \le n f_2^2$.
6. **NP-Hardness**: Section 9 above (`PARTITION` / `3-PARTITION` reduction) remains exact for Decision Problem `WAP-D` with general durations $h_j$, fixing the unit-duration (`h_j = 1`) polynomial flaw in the original manuscript.
