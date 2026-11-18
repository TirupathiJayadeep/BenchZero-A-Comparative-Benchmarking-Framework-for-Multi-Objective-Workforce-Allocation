# Environment Report — Phase 0A

> **Status (package v1.2):** Environment report confirming facts F1–F7.

**Date:** 2026-11-18  
**Python:** 3.13.5 (C:\Users\admin\AppData\Local\Programs\Python\Python313\python.exe)  
**OS:** Windows

## Installed Versions

| Package | Version |
|---|---|
| numpy | 2.4.0 |
| scipy | 1.16.3 |
| pandas | 2.3.3 |
| matplotlib | 3.11.1 |
| pymoo | 0.6.2 |
| ortools | 9.15.6755 |
| pytest | 9.0.2 |
| pytest-cov | 7.1.0 |

## Environment Fact Verification

### F1 — `scipy.optimize.milp` accepts `time_limit` and `mip_rel_gap`

**CONFIRMED.** Signature: `milp(c, integrality, bounds, constraints, options)`. The `options` dict accepts `time_limit` and `mip_rel_gap` without error. Tested with a 2-variable integer program; both options accepted. scipy 1.16.3.

### F2 — milp result exposes `status`, `x`, `mip_gap`, `mip_dual_bound`

**CONFIRMED.** Result attributes: `fun, message, mip_dual_bound, mip_gap, mip_node_count, status, success, x`. All present and functional. Tested: `status=0, x=[0. 1.], mip_gap=0.0, mip_dual_bound=-1.0`.

### F3 — pymoo `PolynomialMutation(prob, prob_var, eta)` semantics

**CONFIRMED with clarification.** `PolynomialMutation.__init__` signature: `(self, prob=0.9, eta=20, at_least_once=False, **kwargs)`. Here `prob` is the **per-individual** mutation probability (default 0.9). The per-variable rate `prob_var` is **inherited** from the `Mutation` base class and accessible as an attribute; it defaults to `min(0.5, 1/n_var)` when not set. To set per-variable probability, pass `prob_var=1.0/L` via `**kwargs`.

**Correct usage:** `PolynomialMutation(prob=1.0, eta=pm_eta, prob_var=1.0/L)` — this sets per-individual=1.0 (always mutate) and per-variable=1/L.

### F4 — pymoo `SBX(prob, eta, prob_var)` semantics

**CONFIRMED with clarification.** `SBX.__init__` signature: `(self, prob_var=0.5, eta=15, prob_exch=1.0, prob_bin=0.5, n_offsprings=2, **kwargs)`. Here `prob_var` is the per-variable exchange probability (default 0.5). The per-individual crossover probability `prob` is inherited from `Crossover(n_parents, n_offsprings, prob=0.9)` and can be passed via `**kwargs`.

**Correct usage:** `SBX(prob=sbx_pc, eta=sbx_eta)` where `prob=0.9` sets per-individual crossover probability; `prob_var=0.5` default for per-variable exchange is pymoo's default.

**Note:** The existing code `SBX(prob=SBX_PC, eta=SBX_ETA)` passes `prob` via kwargs to the `Crossover` base class, which is correct for the per-individual probability.

### F5 — pymoo termination classes importable

**CONFIRMED.** All three classes import without error:
- `pymoo.termination.max_eval.MaximumFunctionCallTermination` ✅
- `pymoo.termination.max_time.TimeBasedTermination` ✅
- `pymoo.termination.collection.TerminationCollection` ✅

No callback fallback needed.

### F6 — `get_reference_directions("das-dennis", 3, n_partitions=6)` returns 28 rows

**CONFIRMED.** Results: 3-objective p=6 → **28 rows** ✅ (expected 28). 4-objective p=6 → **84 rows** (expected 84). Both match C(p+d-1, d-1) formula.

### F7 — OR-Tools CP-SAT provides required API

**CONFIRMED.** All requirements met (ortools 9.15.6755):
- `AddMultiplicationEquality`: ✅ works
- `AddHint`: ✅ works
- `solver.parameters.max_time_in_seconds`: ✅ accessible
- `solver.parameters.random_seed`: ✅ accessible
- `solver.parameters.num_workers`: ✅ accessible
- `solver.parameters.num_search_workers`: ✅ accessible
- Status values: `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `MODEL_INVALID`, `UNKNOWN` all present ✅

## Summary

| Fact | Status |
|---|---|
| F1 | **CONFIRMED** |
| F2 | **CONFIRMED** |
| F3 | **CONFIRMED** (prob=per-individual; prob_var=per-variable via kwargs) |
| F4 | **CONFIRMED** (prob_var=per-variable; prob=per-individual via Crossover base) |
| F5 | **CONFIRMED** (all three classes importable; no fallback needed) |
| F6 | **CONFIRMED** (28 and 84 rows as expected) |
| F7 | **CONFIRMED** (all API elements present and functional) |

**Result: All seven facts confirmed. No blocking issues.**

