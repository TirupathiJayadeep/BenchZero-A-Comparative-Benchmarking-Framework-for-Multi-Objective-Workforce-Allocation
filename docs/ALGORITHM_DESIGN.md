# ALGORITHM_DESIGN.md

> **Status (package v1.2):** content tagged **[APPROVED Dn]** is a *proposal awaiting author approval* and must **not** be implemented until `DECISION_REGISTER.md` shows Dn as APPROVED. Untagged content is paper-derived or approval-independent engineering detail. Decisions are tracked only in `DECISION_REGISTER.md`.


Complete design of all eight solvers and their shared components. Formulas: `MATHEMATICAL_MODEL.md` (MM). Parameter values: `BENCHMARK_DESIGN.md` §2 (named `like_this`). Interfaces: `SYSTEM_ARCHITECTURE.md` (SA) §4–5.

---

## 0. Known defects of the existing code that the new implementation MUST NOT reproduce

| # | Existing behaviour (file) | Required behaviour |
|---|---|---|
| 1 | `PolynomialMutation(prob=1/L)` in `meta_nsga2.py`. In pymoo 0.6.2 `prob` is the **per-individual** mutation probability; the per-variable rate is `prob_var` (default `min(0.5, 1/n_var)`). With `prob=1/L` individuals almost never mutate. | `PolynomialMutation(prob=1.0, prob_var=1.0/L, eta=pm_eta)`; guarded by operator-semantics tests (TESTING §4.3) |
| 2 | `DefaultMultiObjectiveTermination(n_max_gen=300, period=20)` stops early on convergence; budget compared only after the run | Fixed evaluation budget + enforced wall-clock cap (§5.1) |
| 3 | f3/f4 differ from the paper; λ = 10; feasibility tested with `== 0.0` | MM §5.3–5.4; `feas_tol` |
| 4 | Greedy silently under-staffs (`min(r_j, eligible)`) and reports it as "completed" | Under-staffed result is returned **flagged infeasible** (§3) |
| 5 | pymoo `result.X` may contain least-infeasible members when no feasible solution exists | Output = feasible archive only (§5.2) |
| 6 | `non_dominated_filter` uses O(N²) Python loops and keeps duplicates | Vectorized, optional `unique` (PARETO_METRICS §9) |
| 7 | `WAPInstance` nested `__dataclass_params__` is ineffective | `@dataclass(frozen=True, eq=False)` |
| 8 | Experiment parameters live inside `instances.json` and are loaded at import time | `configs/experiment.json` + `ExperimentConfig` |

## 1. Shared components

### 1.1 Decoding and repair (`solvers/meta/common.py`, `decode_population`) **[APPROVED D16]**
Genotype x ∈ [0,1]^{n·m}, index i·m + j ↔ x_ij.
```
decode(x_row):                              # returns bool (n,m)
    X = (x_row.reshape(n,m) >= 0.5) AND availability
    for each worker i with  X[i] @ h > c[i]:            # recompute load, no incremental drift
        tasks = indices j with X[i,j] = True, sorted by (h[j] ascending, j ascending)
        for j in tasks:
            if X[i] @ h <= c[i]: break
            X[i,j] = False
    return X
```
Staffing (C3) is **not** repaired; it is handled by constraint handling (§1.2). The "drop shortest task first" rule is inherited from the old SPEC (documented, not tuned).
`decode_population(x)` maps (P, n·m) → (P, n, m).

### 1.2 Constraint handling (identical for all four metaheuristics) **[APPROVED D2, D16]**
`evaluate_batch` gives [f1,f2,f3,f4]. Constraint value G = f4 − `feas_tol`; CV = max(G, 0). **Feasibility-first rule** (Deb 2002): feasible beats infeasible; two infeasible solutions: smaller CV wins; two feasible solutions: Pareto/scalar comparison of (f1,f2,f3). NSGA-II/III obtain this from pymoo through `out["G"] = G`; MOEA/D and SA-GA implement `better(child, current)` in `common.py` (see §5.5/5.6).

### 1.3 Running normalizer (`RunningNormalizer`, used by MOEA/D and SA-GA only) **[APPROVED D16]**
State: `ideal` (3,), `nadir` (3,).
```
update_ideal(F3_rows):  ideal = elementwise_min(ideal, F3_rows.min(axis=0))     # called for every evaluated child (feasible or not, until a feasible exists; afterwards feasible rows only)
update_nadir(pop_F3, pop_feasible_mask):
    base = pop_F3[mask] if mask.any() else pop_F3
    nadir = base.max(axis=0)                                                   # called once per generation / sweep of N evaluations
scale = max(nadir − ideal, 1e-12)
tcheby(f3vec, w) = max_k  w_k * (f3vec_k − ideal_k) / scale_k
```
Weights with zero components are replaced by `1e-6` for scalarization only (neighbour distances use the original weights).

### 1.4 Reference directions **[APPROVED D16; 28 vectors presuppose three objectives, D4]**
`pymoo.util.ref_dirs.get_reference_directions("das-dennis", 3, n_partitions=das_dennis_partitions)` → C(p+2, 2) = 28 vectors for p = 6. Order as returned by pymoo (deterministic).

### 1.5 Operators **[APPROVED D16]**
Use pymoo operators in **all** metaheuristics (also in custom ones) so that variation is identical:
`SBX(prob=sbx_pc, eta=sbx_eta)` (per-variable exchange prob. 0.5 = pymoo default), `PolynomialMutation(prob=1.0, prob_var=1/L, eta=pm_eta)`, `FloatRandomSampling()`, bounds [0,1]. Custom algorithms call the operators' `do(problem, population, parents=...)` on `pymoo.core.population.Population` objects. The pymoo API differs across versions (0.6.2 operators take a `random_state` argument); the implementer must read the installed version's signatures, record the version in the manifest, and satisfy TESTING §4.3.

### 1.5a Seeding
Every stochastic run starts with `np.random.seed(seed)` and `random.seed(seed)` (pymoo's `minimize(seed=seed)` does this for NSGA-II/III; custom algorithms do it explicitly). Custom code draws only from `np.random`. Runs must therefore execute in **separate processes or strictly sequentially**, never in threads of one process.

### 1.6 Archive (`pareto/archive.py`) **[APPROVED D10]**
Stores feasible non-dominated points with payload (bit-packed X).
```
Archive.update(F3_new (k,3), payload_new (k,bytes)):
    if k == 0: return
    merge old and new; remove duplicates (MM §10 rule, keep first);
    mask = non_dominated_mask(merged_F3);  keep mask rows
```
No capacity cap (the front size of a 3-objective problem with 30,000 evaluations is bounded by the number of evaluations; memory per member = ceil(n·m/8) bytes + 24 bytes).

## 2. Common conventions for all solvers **[budgets APPROVED D5, D6; conventions APPROVED D21]**
- Inputs: `WAPInstance`, `budget_s` (seconds), `seed` (None for deterministic solvers).
- Output: `RawSolve` (SA §5) → `SolverAdapter.run` rescoring.
- Budgets: heuristics ignore `budget_s` but record runtime; metaheuristics obey `meta_max_evaluations` **and** `budget_s`; exact solvers obey `budget_s` as the shared budget (D5).
- Never relax constraints, never drop instance data, never use solver-internal objective values.

## 3. Greedy-Cost (`greedy_cost`) **[APPROVED D16 — inherited from the existing code; paper gives only "cheapest-feasible-worker-first"]**
Purpose: cheapest-feasible-worker-first constructive heuristic. Deterministic. Ignores skills by design (paper: "cheapest-feasible-worker-first").
```
X = zeros(n,m) bool; rem = capacity.copy()
order = tasks sorted by (total demand Σ_k d_jk descending, j ascending)
for j in order:
    eligible = { i : A[i,j] and rem[i] >= h[j] }
    sort eligible by (cost ascending, i ascending)
    take = first min(r_j, |eligible|) workers
    for i in take: X[i,j] = True; rem[i] -= h[j]
return X
```
Rules: `rem[i] >= h[j] − 1e-12`. If any task receives fewer than r_j workers the result is returned **as is**; the adapter marks it infeasible (f4 > feas_tol); status = COMPLETED; `metadata["understaffed_tasks"] = [j…]`. Evaluations = 1. Complexity O(m·n log n).
Tests: T0 hand trace; determinism; under-staffing flagged on a purpose-built infeasible-for-greedy instance; result feasible on all 15 benchmark instances is **not asserted** (report only).

## 4. List-Balance (`list_balance`) **[APPROVED D16 — paper gives only "priority-rule list scheduling minimizing running workload variance"]**
Purpose: priority-rule list scheduling that minimizes the running workload variance. Deterministic.
Key fact: adding duration h to worker i changes Σ L² by 2·L_i·h + h², and the mean changes identically for every i; therefore the worker that minimizes the resulting variance is the **currently least-loaded eligible worker**.
```
X = zeros; load = zeros(n)
order = tasks sorted by (h_j · r_j descending, j ascending)        # longest total work first
for j in order:
    for _ in range(r_j):
        eligible = { i : A[i,j] and not X[i,j] and load[i] + h[j] <= c[i] }
        if empty: break                                             # task stays under-staffed
        i* = argmin over eligible of (load[i], cost[i], i)          # lexicographic tie-break
        X[i*,j] = True; load[i*] += h[j]
return X
```
Same under-staffing handling and metadata as Greedy-Cost. Complexity O(Σ r_j · n).
Tests: T0 hand trace; property test "after each assignment the chosen worker has minimal load among eligible"; determinism.

## 5. Metaheuristics **[APPROVED D6, D10, D13, D16]**

### 5.1 Common run protocol (all four)
Parameters: `meta_population`, `meta_max_evaluations` = E, `budget_s` = `meta_budget_seconds`, operators §1.5.
- Problem object `WAPProblem(instance)`: n_var = n·m, xl = 0, xu = 1, n_obj = 3, n_ieq_constr = 1; `_evaluate` decodes (§1.1), calls `evaluate_batch`, sets `F = f[:, :3]`, `G = (f4 − feas_tol)[:, None]`.
- **Stop when evaluations == E (exactly) or elapsed ≥ budget_s.** `termination_reason` ∈ {`eval_budget`, `time_cap`}. Status follows the precedence rule of SYSTEM_ARCHITECTURE §4.2: TIME_LIMIT if the cap fired (**even if the archive is empty**); otherwise NO_FEASIBLE_FOUND if the run ended by `eval_budget` with an empty archive; otherwise COMPLETED.
- Population evaluations counted by one counter `evaluations` (initial population included).
- Output = archive (§1.6) decoded to bool matrices; `metadata` ⊇ {population, E, final_population_feasible_fraction, archive_size, generations_completed, pymoo_version}.

### 5.2 Archive collection
Every population evaluated (initial, every generation) is scanned: feasible members (CV = 0) are passed to `Archive.update(F3, packbits(X))`. Final answer = archive contents (D10).

### 5.3 NSGA-II (`nsga2`) **[APPROVED D6, D10, D16]**
pymoo `NSGA2(pop_size=meta_population, sampling=FloatRandomSampling(), crossover=SBX(...), mutation=PolynomialMutation(...), eliminate_duplicates=True)`; `minimize(problem, algorithm, termination, seed=seed, verbose=False, callback=ArchiveCallback)`.
Termination: `TerminationCollection(MaximumFunctionCallTermination(E), TimeBasedTermination(budget_s))` (import paths `pymoo.termination.max_eval`, `pymoo.termination.max_time`, `pymoo.termination.collection` in 0.6.x). If a class is missing in the installed version, use `get_termination("n_eval", E)` plus a `Callback` that sets `algorithm.termination.force_termination = True` when the time cap is hit. Either way TESTING §4.4 (exact evaluation count) must pass. With pop 100, E = 30,000 ⇒ 1 initial + 299 offspring generations.
`ArchiveCallback.notify(algorithm)`: feasible members of `algorithm.pop` (CV = 0) → decode `pop.get("X")` → archive update.

### 5.4 NSGA-III (`nsga3`) **[APPROVED D6, D10, D16]**
Identical to §5.3 with `NSGA3(ref_dirs=§1.4, pop_size=meta_population, …)`. Population 100 ≥ 28 reference directions. Same termination, callback, archive.

### 5.5 MOEA/D (`moead`) — custom, Tchebycheff decomposition **[APPROVED D6, D13, D16; Tchebycheff is paper-derived (Table 2)]**
Parameters: N = number of reference directions (28), T = `moead_neighbours` = 15, δ = `moead_prob_neighbor_mating` = 0.9, n_r = `moead_nr` = 2.
```
W = das_dennis(3, p)                         # (N,3)
B[i] = indices of the T closest weight vectors to W[i] (Euclidean, includes i; ties by index)
pop_x = FloatRandomSampling (N × L);  decode; evaluate; evaluations = N
normalizer.update_ideal(all F3);  normalizer.update_nadir(pop)
archive.update(feasible initial members)
while evaluations < E and elapsed < budget_s:
    for i in np.random.permutation(N):
        if evaluations >= E or elapsed >= budget_s: break
        pool = B[i] if rand() < δ else range(N)
        a, b = two distinct random indices from pool
        child = PM( first offspring of SBX(pop_x[a], pop_x[b]) )
        decode; evaluate (1 evaluation);  normalizer.update_ideal(child F3)
        buffer child if feasible
        replaced = 0
        for k in np.random.permutation(pool):
            if better(child, pop[k], W[k]): pop[k] = child; replaced += 1
            if replaced == n_r: break
    normalizer.update_nadir(pop); flush buffer into archive
final flush
better(c, cur, w):
    if cv_c < cv_cur: return True
    if cv_c > cv_cur: return False
    return tcheby(F3_c, w) <= tcheby(F3_cur, w)
```
Evaluation count is exactly E (the stop check precedes every child). With N = 28 and E = 30,000 the algorithm performs 1,070 full sweeps plus 12 further children. Status/guarantee as §5.1. Reason for a custom implementation: constraint handling and exact evaluation accounting must match the other three algorithms.

### 5.6 SA-GA hybrid (`saga`) — custom **[APPROVED D13, D16; paper gives only "genetic operators with simulated-annealing acceptance"]**
Population P = `meta_population` = 100, one Das-Dennis weight per individual cyclically (`w_i = W[i mod 28]`), temperature T_g = `saga_T0` · `saga_alpha`^g (g = generation index, T_0 = 0.1 acts on the normalized scalar scale of §1.3), generation = sweep over the population.
```
pop_x = random sampling; decode; evaluate (P evaluations); normalizer init; archive init
g = 0
while evaluations < E and elapsed < budget_s:
    T = saga_T0 * saga_alpha**g
    for i in range(P):
        if evaluations >= E or elapsed >= budget_s: break
        j = random index != i
        child = PM( first offspring of SBX(pop_x[i], pop_x[j]) )
        decode; evaluate (1 evaluation); normalizer.update_ideal(child F3); buffer if feasible
        if cv_child < cv_i:             accept
        elif cv_child > cv_i:           reject
        else:
            delta = tcheby(F3_child, w_i) − tcheby(F3_i, w_i)
            accept if delta <= 0 else accept with probability exp(−delta / T)
        if accept: pop[i] = child
    normalizer.update_nadir(pop); flush buffer into archive; g += 1
```
E = 30,000 ⇒ 1 initial + 299 full generations. When T underflows to 0 (T < 1e-300), treat as 0 (greedy acceptance). SA-GA hyper-parameters are fixed (no tuning).

### 5.7 Metaheuristic edge cases
- No feasible solution ever found → empty archive → NO_FEASIBLE_FOUND if the run ended by `eval_budget`, TIME_LIMIT (with `n_feasible = 0`) if it ended by the time cap (a legitimate result; not an error).
- Instance with n·m small (e.g., T0, L = 6): operators still valid; tests use tiny budgets.
- `seed is None` → `ConfigError`.
- Time cap smaller than needed for the initial population: stop after the initial population is evaluated (never mid-batch) and report TIME_LIMIT.

## 6. MILP + augmented ε-constraint (`milp_eps`) — exact family, model `milp_mad_proxy` **[APPROVED D3, D4, D5, D17, D18; the augmented ε-constraint mechanism is paper-derived]** (the f3 rows follow the approved D1)

Backend: `scipy.optimize.milp` (HiGHS). Verified in scipy 1.18.1: options available are `disp, node_limit, presolve, time_limit, mip_rel_gap`; result exposes `status, success, x, fun, mip_node_count, mip_dual_bound, mip_gap`. **There is no thread-count option**; HiGHS may use several threads. Record `os.cpu_count()` in the manifest and state this in REPRODUCIBILITY.

### 6.1 Model construction (`build_model(instance) -> BaseModel`)
Variable vector order: `[x (n·m, index i·m+j), d⁺ (n), d⁻ (n), z (m·K, index j·K+k), s2, s3]`. Integrality = 1 for x, 0 otherwise. Bounds: x ∈ [0, A_ij]; others [0, ∞). Constraints M1–M6 of MM §8.1 are built as `scipy.sparse.csr_array`; M5/M6 rows are the only ones that change with ε (build once, update bounds).

### 6.2 Status mapping (per sub-solve → `PointStatus`)

| scipy result | Condition | PointStatus | Treated as |
|---|---|---|---|
| status 0 | `mip_gap is None` or `mip_gap ≤ 1e-6` | OPTIMAL | proven optimal for the model |
| status 0 | `mip_gap > 1e-6` | FEASIBLE | incumbent only; gap recorded |
| status 1 | `x is not None` | FEASIBLE | incumbent, `termination="time_limit"` |
| status 1 | `x is None` | TIME_LIMIT | no solution |
| status 2 | | INFEASIBLE | sub-problem infeasible |
| status 3 | | MODEL_INVALID | bug (the model is bounded by construction) |
| status 4 or exception | | UNKNOWN | message stored |

Pass `mip_rel_gap = 1e-6` in the options (parameter `mip_rel_gap`, BENCHMARK_DESIGN §2) so that status 0 normally implies gap ≤ 1e-6; the mapping rule above is still applied to the returned `mip_gap`. If `mip_gap` is `None`, store `None` and classify a status-0 result as OPTIMAL only when `success` is True.

### 6.3 Procedure
```
B = budget_s; payoff_total = payoff_fraction * B                      # payoff_fraction = 0.10
payoff = []
for k in (F1, MAD, F3):                                              # single-objective solves, time = payoff_total/3 each
    res = solve(objective_k, no eps rows)
    if PointStatus == INFEASIBLE: return INFEASIBLE_INSTANCE (empty)
    if no incumbent:             return (TIME_LIMIT if the sub-solve PointStatus is TIME_LIMIT else NO_FEASIBLE_FOUND), termination "payoff_failed:"+k
    payoff.append( (f1, MAD, f3) of res.x on the PROXY model )
ideal_k, nadir_k, range_k per MM §8.3
grid points = [(e2, e3) for t2 in 0..g−1 for t3 in 0..g−1]           # row-major, ε_k per MM §8.3 (single value if range < 1e-9)
remaining = B − elapsed
for idx, (e2, e3) in enumerate(points):
    if remaining <= 0: mark all remaining points {status: TIME_LIMIT, termination: "budget_exhausted_before_start"}; break
    tb = max(1.0, remaining / (len(points) − idx))                  # roll-forward allocation (D5)
    res = solve(augmented objective, M5/M6 with ε = (e2, e3), time_limit = tb)
    record point; remaining −= res.wall
    if incumbent: X_list.append(reshape(x[:n·m]) > 0.5)
RunStatus (precedence rule of SYSTEM_ARCHITECTURE §4.2): INFEASIBLE_INSTANCE if a payoff solve proved infeasibility; else TIME_LIMIT if the global budget ended before the payoff phase or the sweep could attempt every planned sub-problem; else NO_FEASIBLE_FOUND if every sub-problem was attempted and no incumbent exists; else COMPLETED
```
Output: all incumbents (deduplicated by X identity) → adapter rescoring on true f2; `model = "milp_mad_proxy"`; `points` list per MM/SA §4.3; `metadata` ⊇ {payoff, ranges, grid_size, solver_threads_note, scipy_version}.
Claims: a point with status OPTIMAL is optimal for the **augmented ε-problem on the MAD-proxy model only**.
Edge cases: duplicate points across ε; infeasible ε-points (expected near the corners); `range_k < 1e-9`; n·m up to 8,000 binaries on medium instances (run only on small and medium: `exact_on_large = false` ⇒ RunStatus NOT_RUN on large, written by the runner without calling the solver).
Tests: T0 and a 4×3 random instance compared with brute force on the proxy objectives (MM §8.1): every OPTIMAL point must be non-dominated w.r.t. all brute-force proxy vectors; model-correctness test (M3/M4 reproduce MAD and f3 for random X).

## 7. CP model with lexicographic ordering (`cp_lex`) — exact family, model `cp_true_std_quantized` **[mechanism PAPER-DERIVED (D11); everything else APPROVED D3, D4, D5, D17]** (the f3 rows follow the approved D1)

Backend: OR-Tools CP-SAT (`ortools.sat.python.cp_model`). Parameters: `cp_workers` (default 1, for determinism), `random_seed = 0` fixed, `max_time_in_seconds` per stage.

### 7.1 Model construction (`build_cp_model(q)` with quantized data `q` from `quantize.py`, MM §8.2)
- BoolVar x[i][j] (fixed to 0 where A_ij = 0 by not creating it or adding x == 0).
- IntVar L[i] ∈ [0, c'_i] with `L[i] == Σ_j h'_j x[i][j]`.
- Capacity is implied by the domain of L[i].
- Staffing: `Σ_i x[i][j] >= r_j`.
- IntVar z[j][k] ∈ [0, d'_jk], `z[j][k] >= d'_jk − Σ_i s'_ik x[i][j]`.
- Squares: IntVar sq[i] ∈ [0, c'_i²], `AddMultiplicationEquality(sq[i], [L[i], L[i]])`; S1 = Σ L[i] (IntVar ∈ [0, Σc']), S1sq via `AddMultiplicationEquality`, `V = n·Σ sq[i] − S1sq` (IntVar ∈ [0, n·Σ c'²]).
- Objective expressions: F1' = Σ ρ'_i h'_j x_ij; V (for f2); F3' = Σ z.
Domains must be tight (see MM §8.2); int64 overflow check: assert `n·Σ c'_i² < 2^62` else raise `SolverError("quantized variance overflow")`.

### 7.2 Procedure **[APPROVED D17; lexicographic mechanism paper-derived, D11]**
```
orders = all 6 permutations of (F1, V, F3)
stages = 6 * 3 = 18 ;   remaining = budget_s
for order in orders:
    model = fresh copy of base model; hint = last feasible solution found (if any)
    bounds = {}
    for pos, obj in enumerate(order):
        tb = max(1.0, remaining / (stages_left))                       # roll-forward
        minimize obj subject to previously fixed bounds
        record stage status; remaining −= wall
        if status == OPTIMAL:  bound[obj] = optimal value ; add constraint obj <= bound
        elif status == FEASIBLE: bound[obj] = incumbent value ; add constraint obj <= incumbent ; mark point "not_proven"
        else (INFEASIBLE / UNKNOWN / TIME_LIMIT / MODEL_INVALID): abort this ordering (no point)
    if all three stages produced a solution: X = solution of the last stage → candidate point
        point status = OPTIMAL if all three stages OPTIMAL else FEASIBLE
```
Output: up to 6 solutions (deduplicate identical X) → rescored on the **original** instance. `model = "cp_true_std_quantized"`. Metadata: quantization errors, `cp_workers`, ortools version, per-stage statuses.
Status mapping: CP-SAT OPTIMAL→OPTIMAL; FEASIBLE→FEASIBLE; INFEASIBLE→INFEASIBLE; MODEL_INVALID→MODEL_INVALID; UNKNOWN→TIME_LIMIT if elapsed ≥ 0.95 × stage limit else UNKNOWN.
RunStatus (precedence rule of SYSTEM_ARCHITECTURE §4.2): INFEASIBLE_INSTANCE if the first stage of the first ordering is INFEASIBLE; else TIME_LIMIT if the shared budget was exhausted before all 18 stages were attempted; else NO_FEASIBLE_FOUND if all stages were attempted and no point exists; else COMPLETED
Claims: an OPTIMAL point is lexicographically optimal for the quantized model; because lexicographic optima are Pareto-optimal, it is Pareto-optimal for the quantized true-std model. **At most six points exist**; the paper's "CP model" front is therefore a six-point sample and its hypervolume will reflect that. Do not add ε-sweeps to "improve" it (would change the paper's method).
Tests: T0 brute-force (all six lexicographic optima must equal brute-force lexicographic minima); quantization safety test (quantized-feasible ⇒ original-feasible on random X); variance identity V = n²·std² on random integer loads.

## 8. Complexity summary

| Solver | Time per run (dominant term) | Memory |
|---|---|---|
| greedy_cost | O(m n log n) | O(nm) |
| list_balance | O(Σ r_j · n) | O(nm) |
| NSGA-II/III | E evaluations × O(P·n·m) decode/evaluate share + pymoo sorting O(P²) per generation | O(P·n·m) + archive |
| MOEA/D, SA-GA | E evaluations × O(n·m) | O(P·n·m) + archive |
| milp_eps | worst case exponential; 49 + 3 MILPs | sparse model O(nm) |
| cp_lex | worst case exponential; 18 CP solves | O(nm) |

## 9. Requirements each solver must satisfy (checklist used by ACCEPTANCE_CRITERIA)
1. Returns only structurally valid X (C2, C4) — verified by `run()`.
2. Never uses `seed` when deterministic; same (instance, seed, config) ⇒ identical X list for heuristics, metaheuristics, `cp_lex` with `cp_workers = 1`; `milp_eps` deterministic given the same HiGHS build (document, test with 2 repeats on a small instance with a generous time limit).
3. Honors budgets (tolerance: wall-clock overshoot ≤ 5 s + 10 % of the cap for metaheuristics; ≤ 10 s for exact solvers).
4. Reports the correct `RunStatus`/`PointStatus`/`termination_reason`.
5. Documents its guarantee exactly as in RESEARCH_SPECIFICATION §3.
