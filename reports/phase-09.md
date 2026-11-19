# Phase 9 Implementation Report: MILP + Augmented ε-Constraint

**Date**: 2026-11-19  
**Phase**: Phase 9 — MILP + Augmented ε-Constraint (`milp_eps`)  
**Status**: COMPLETED  
**Approval Gate**: D1, D3, D4, D5, D17, D18 Approved  

---

## 1. Implemented Components

| Module | Description |
|---|---|
| `benchzero/solvers/exact/milp_eps.py` | HiGHS MILP solver (`scipy.optimize.milp`) implementing the linear MAD proxy model `milp_mad_proxy`. Includes sparse COO matrix builder, payoff table computation, augmented ε-constraint formulation with $\delta = 10^{-3}$, roll-forward budget management, and per-point record tracking |
| `benchzero/solvers/exact/__init__.py` | Package init with re-exports |
| `tests/test_exact_milp.py` | Verification tests SV-50..SV-53, SV-36, contract tests |
| `tests/test_status_mapping.py` | Status mapping tests SV-60 and precedence test SV-62 |

---

## 2. Test Verification

Tests in `tests/test_exact_milp.py` and `tests/test_status_mapping.py`: **8 tests, all passing**:
- `SV-50`: Model correctness: evaluating auxiliary variables ($d^+, d^-, z$) over 200 random assignments matches proxy MAD and $f_3$ within $10^{-9}$ → PASS
- `SV-51`: Payoff solves equal brute-force minima of $f_1$ (140.0), MAD (0.8889), and $f_3$ (0.0) on T0 within $10^{-6}$ → PASS
- `SV-52`: Optimal points feasible, not dominated by any brute-force proxy vector, and satisfy ε-bounds → PASS
- `SV-53`: Stored $F$ uses rescored true $f_2$ and satisfies Proposition 1 ($\text{MAD} \le f_2 \le \sqrt{n}\cdot \text{MAD}$) → PASS
- `SV-60`: `scipy.optimize.milp` status mapping to `PointStatus` (optimal, feasible, time_limit, infeasible, model_invalid, unknown) → PASS
- `SV-62`: Exact solver run-level status derivation precedence → PASS
- `SV-36`: Budget overshoot guard: $2\text{s}$ run on M1 stops without exception with wall time $\le 2\text{s} + 10\text{s}$ → PASS
- Contract tests `SV-01..SV-07`: `milp_eps` satisfies all contract requirements, sets `model = "milp_mad_proxy"`, and populates `points` list with valid `PointStatus` values → PASS

---

## 3. Informational Benchmark: M1 Run Status Counts

Evaluated on $M_1$ ($n=100$ workers, $m=20$ tasks, 2,000 binary variables) with $15\text{s}$ budget:
- **Run status**: `TIME_LIMIT`
- **Termination reason**: `payoff_failed:f1`
- **Subproblem status counts**: `{"time_limit": 1}`
- **Wall-clock runtime**: 1.02 seconds (payoff subproblem budget strictly honored)
- **Feasible solutions found**: 0 (stopped at payoff phase before grid sweep)

---

## 4. Acceptance Criteria Verification

- **AC-P9-1**: `milp_eps` registered, solves linear MAD proxy model, records per-point records with `PointStatus`. Status: PASS.
- **AC-P9-2**: Payoff table matches brute-force minima, rescoring uses true $f_2$ while honoring theoretical bounds. Status: PASS.
- **AC-P9-3**: Status mapping and precedence rules fully verified. Status: PASS.

