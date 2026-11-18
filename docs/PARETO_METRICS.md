# PARETO_METRICS.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Exact definitions, normalization, reference-point rules, algorithms, edge cases and validation tests for the Pareto operations (`benchzero/pareto/`) and the four quality indicators (`benchzero/metrics/`). Objective definitions: `MATHEMATICAL_MODEL.md` (MM). Decision status: D8 PAPER-DERIVED; **D4, D7, D9, D21 PENDING** (see `DECISION_REGISTER.md`).

All indicators operate in the 3-D space (f1, f2, f3) on **feasible solutions only**; all objectives are minimized. **[APPROVED D4: the paper's Eq. (11) uses k ≤ 4; the 3-D restriction applies to every section of this document.]**

---

## 1. Inputs and outputs

| Function | Input | Output |
|---|---|---|
| `build_reference_front(list_of_F3)` | per-run arrays (Ni,3) of feasible (f1,f2,f3) from **all** solvers and seeds of ONE instance | `R` (P,3), non-dominated, deduplicated, plus `contributions` (dict solver → number of R points first contributed) |
| `Normalizer.from_reference(R)` | R | object with `ideal`, `range`, `.apply(F)` |
| `hv_3d(F_norm, ref)` | (N,3), ref (3,) | float ≥ 0 |
| `relative_hv(A_norm, R_norm, ref)` | | float in [0,1] |
| `igd_plus(A_norm, R_norm)` | | float ≥ 0 or NaN |
| `eps_plus(A_norm, R_norm)` | | float or NaN |
| `spread_3d(A_norm, R_norm)` | | float ≥ 0 or NaN |

`A` is always the **non-dominated, deduplicated** subset of a run's feasible solutions (`SolverResult.front_F3`).

## 2. Normalization **[APPROVED D7 — the paper normalizes with payoff-table bounds]**

For instance I with reference front R:
ideal_k = min_{z∈R} z_k, nadir_k = max_{z∈R} z_k, range_k = nadir_k − ideal_k; **if range_k < 1e-12 set range_k = 1.0**.
Normalized vector: f̃_k = (f_k − ideal_k)/range_k.
Consequences: every point of R lies in [0,1]³ (ideal ↦ 0, nadir ↦ 1). A feasible point of a run that is dominated may exceed 1 in some coordinate; it can never be below 0 because R's ideal equals the minimum over the union of all feasible solutions (the minimizer of one objective over a set is always attained by a non-dominated point).
Normalization is **per instance** and identical for all solvers on that instance. It depends on every solver's results, therefore indicators can only be computed after all runs of the instance are finished (two-stage pipeline: run → metrics).

## 3. Reference front — PAPER-DERIVED (D8; Algorithm 1 steps 3–4)

R(I) = non-dominated, deduplicated union of the feasible (f1,f2,f3) of every stored run of instance I (all solvers, all seeds, **after rescoring on the true objectives**, including exact solvers' proxy/quantized-model solutions).
- Runs with RunStatus ERROR or NOT_RUN contribute nothing.
- If R is empty (no solver found a feasible solution): the instance is **invalid for the benchmark** — metrics raise `MetricsError` naming the instance (the acceptance criteria forbid this outcome on the 15 instances).
- Because R depends on the evaluated solver set, results are comparable only within one run directory. Sensitivity analyses that drop solvers (STATISTICAL_ANALYSIS §6) must **recompute R** from the retained solvers.

## 4. Hypervolume (HV) — reference point 1.1 and relative HV are **[APPROVED D7]**

Definition (Lebesgue measure): HV(A; r) = λ( ⋃_{a∈A} [a, r] ), with a ∈ ℝ³ normalized and reference point r.
Reference point: **r = (hv_ref_offset, hv_ref_offset, hv_ref_offset) = (1.1, 1.1, 1.1)** in normalized space.
Rule: points that do not satisfy a_k < r_k for all k are discarded before computing (they contribute 0).
**Relative HV:** HV_rel(A) = HV(Ã; r) / HV(R̃; r) ∈ [0, 1]. HV(R̃; r) > 0 whenever R is non-empty because every R point is ≤ 1 < 1.1.
Both HV_abs_norm = HV(Ã; r) and HV_rel are stored; the Friedman test uses the **seed-mean of HV_rel**.

Algorithm (exact, O(N² log N); verified against pymoo's HV to 1e-15 and fast enough: 5,000 points < 1 s):
```
hv_2d(P, r12):                               # P (k,2) already filtered
    if k == 0: return 0
    P = P sorted by column 0 ascending
    ymin = running minimum of P[:,1]          # np.minimum.accumulate
    xnext = P[1:,0] followed by r12[0]
    return Σ (xnext − P[:,0]) * (r12[1] − ymin)

hv_3d(P, r):
    P = rows with all P < r ; if none: return 0
    zs = sorted unique values of P[:,2]
    vol = 0
    for idx, z in enumerate(zs):
        znext = zs[idx+1] if idx+1 < len(zs) else r[2]
        active = P[P[:,2] <= z][:, :2]
        vol += hv_2d(active, r[:2]) * (znext − z)
    return vol
```
Required property tests: see §10.

## 5. IGD+ (paper Eq. 10, standard form; 3-D space **[APPROVED D4]**)

d⁺(a,z) = ‖max(a − z, 0)‖₂ (component-wise max with 0, Euclidean norm).
IGD⁺(A; R) = (1/|R|) Σ_{z∈R} min_{a∈A} d⁺(a, z), computed in normalized space. Lower is better. The minimum is taken over the solver's solutions A for each reference point z (reference set as the outer loop).
Empty A → NaN.

## 6. Additive ε-indicator (paper Eq. 11 restricted to k = 1..3) **[APPROVED D4]**

I_ε⁺(A; R) = max_{z∈R} min_{a∈A} max_{k∈{1,2,3}} (a_k − z_k), normalized space. Lower is better; value ≤ 0 means A weakly dominates every point of R. Empty A → NaN. (The paper's "k ≤ 4" becomes k ≤ 3 by D4; f4 ≡ 0 would add a zero term and change nothing except clamping at 0.)

## 7. Spread Δ (paper Eq. 12 generalized to 3-D; descriptive only, never ranked) **[APPROVED D9]**

1. Sort A lexicographically by (f1, f2, f3) ascending. Let δ_i = Euclidean distance between consecutive sorted points (i = 1..|A|−1), δ̄ = mean(δ_i).
2. Extreme points of R: e_first = first and e_last = last row of R sorted lexicographically by (f1,f2,f3). δ_f = ‖A_first − e_first‖₂, δ_l = ‖A_last − e_last‖₂.
3. Δ = (δ_f + δ_l + Σ_i |δ_i − δ̄|) / (δ_f + δ_l + (|A|−1)·δ̄). Lower is better; 0 for an equally spaced set that reaches both extremes; Δ can exceed 1.
4. |A| = 1: Δ = 1.0 (convention). |A| = 0: NaN. If the denominator is 0 (all points identical to both extremes): Δ = 0.0.
Limitation to state in the paper: the lexicographic path ordering is a proxy for neighbour structure in 3-D; Δ is reported as supplementary information only.

## 8. Empty-set and degenerate rules (single source of truth) **[APPROVED D21]**

| Situation | HV_abs_norm | HV_rel | IGD⁺ | ε⁺ | Δ | rank handling |
|---|---|---|---|---|---|---|
| Run whose feasible set is empty (`n_feasible = 0`, whatever the status: NO_FEASIBLE_FOUND, TIME_LIMIT, INFEASIBLE_INSTANCE) | 0 | 0 | NaN | NaN | NaN | worst (HV_rel = 0) |
| RunStatus NOT_RUN (exact on large) | 0 | 0 | NaN | NaN | NaN | worst; flagged `not_run=True` in the table |
| RunStatus ERROR | 0 | 0 | NaN | NaN | NaN | worst; flagged `error=True`; acceptance forbids ERROR in the official run |
| |A| = 1 | computed | computed | computed | computed | 1.0 | normal |
| All R points identical in one objective | range_k = 1 → coordinate = 0 for all | normal | normal | normal | normal | normal |
Emptiness is detected from `n_feasible = 0`, **never from the status label**. NaN indicator values are never replaced by 0 or interpolated; ranking for IGD⁺/ε⁺ places NaN last (ties averaged).

## 9. Pareto utilities (`pareto/dominance.py`)

```
dominates(a, b)            -> bool : all(a <= b) and any(a < b)
non_dominated_mask(F, unique=False) -> bool (N,)
    validate: F 2-D, finite (else ValueError)
    order = np.lexsort(F.T[::-1])                       # lexicographic ascending
    keep = []                                           # indices (in sorted order) of retained rows
    for p in order:
        f = F[p]
        if keep:
            K = F[keep]
            if any(all(K <= f, axis=1) & any(K < f, axis=1)): continue          # dominated
            if unique and any(np.all(np.isclose(K, f, rtol=1e-9, atol=1e-12), axis=1)): continue   # duplicate
        keep.append(p)
    mask[keep] = True
```
Correctness note: in lexicographic order no later row can dominate an earlier retained row, so one pass suffices. Complexity O(N·|front|). Keep `K` as a pre-allocated growing array (do not rebuild each iteration).
`non_dominated_set(F, unique=False)` = `F[mask]`; `union(*fronts, unique=True)` concatenates and filters; `dedupe(F, rtol=1e-9, atol=1e-12)` keeps the first of each duplicate group preserving order.
Without `unique`, identical vectors are both retained (neither dominates the other); all indicator code uses `unique=True`.

## 10. Validation tests (all must pass; expected values verified by an independent implementation)

| ID | Test | Expected |
|---|---|---|
| PM-1 | HV of {(0.5,0.5,0.5)}, r = 1.1³ | 0.216 (±1e-12) |
| PM-2 | HV of {(0.2,0.8,0.5),(0.8,0.2,0.5)} | 0.27 (±1e-12) |
| PM-3 | HV of {(0,1,1),(1,0,1),(1,1,0)} | 0.031 (±1e-12) |
| PM-4 | HV of {(1.2,0.1,0.1),(0.5,0.5,0.5)} (first point outside r) | 0.216 |
| PM-5 | 30 random point sets (seeds 0..29, N = 30, uniform [0,1)³): `hv_3d` vs `pymoo.indicators.hv.HV(ref_point=r)` | |diff| ≤ 1e-9 |
| PM-6 | HV vs Monte-Carlo (200,000 uniform samples in [0,1.1]³, fixed seed) for a 6-point set | |diff| ≤ 0.01 |
| PM-7 | Adding a dominated point never changes HV; adding a non-dominated point never decreases HV | property over 100 random cases |
| PM-8 | HV_rel(R) | 1.0 (±1e-12) |
| PM-9 | IGD⁺ with R = {(0,.5,.5),(.5,0,.5),(.5,.5,0),(.2,.2,.6)}, A = {(.1,.6,.6),(.6,.1,.6)} (inputs already normalized) | 0.3386716036 (±1e-9) |
| PM-10 | ε⁺ for the same R, A | 0.6 (±1e-12) |
| PM-11 | IGD⁺(R,R), ε⁺(R,R) | 0, 0 |
| PM-12 | IGD⁺ cross-check vs `pymoo.indicators.igd_plus.IGDPlus(pf=R)` on 20 random cases | |diff| ≤ 1e-9 |
| PM-13 | Spread: A = {(0,.5,.5),(.25,.25,.5),(.5,0,.5)}, same R | 0.5 (±1e-12); single-point A → 1.0 |
| PM-14 | Normalizer: R maps into [0,1]³ with min 0 and max 1 per coordinate; degenerate coordinate (range 0) maps to 0 | exact |
| PM-15 | `non_dominated_mask` vs the O(N²) definition on 200 random sets (including duplicates and ties) | masks equal (`unique=False`) |
| PM-16 | `unique=True` keeps exactly one of any duplicate group | exact |
| PM-17 | T0 brute-force front (MM §11) | the six listed vectors |
| PM-18 | Empty-set rules of §8 for every function | as tabulated |
| PM-19 | Performance: HV for 5,000 random points | < 5 s (marker `slow`) |
