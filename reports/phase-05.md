# Phase 5 Implementation Report: Constructive Heuristics

**Date**: 2026-11-18  
**Phase**: Phase 5 — Heuristics (`greedy_cost`, `list_balance`)  
**Status**: COMPLETED  
**Approval Gate**: D16, D21 Approved  

---

## 1. Overview and Implemented Components

Phase 5 implements the two deterministic constructive heuristics specified in `ALGORITHM_DESIGN.md` §3 and §4:
1. **Greedy-Cost (`greedy_cost`)**:
   - Location: `benchzero/solvers/heuristics/greedy_cost.py`
   - Purpose: Cheapest-feasible-worker-first constructive heuristic.
   - Ordering: Tasks sorted by total demand $\sum_k d_{jk}$ descending, broken by task index $j$ ascending.
   - Assignment: Up to $r_j$ cheapest available workers satisfying capacity constraint ($\text{rem}_i \ge h_j - 10^{-12}$).
   - Under-staffing handling: Returns candidate assignment as is; understaffed tasks recorded in `metadata["understaffed_tasks"]`.
2. **List-Balance (`list_balance`)**:
   - Location: `benchzero/solvers/heuristics/list_balance.py`
   - Purpose: Priority-rule list scheduling minimizing running workload variance.
   - Ordering: Tasks sorted by total workload $h_j \cdot r_j$ descending, broken by task index $j$ ascending.
   - Assignment: Iteratively assigns the currently least-loaded eligible worker, with ties broken lexicographically by $(load_i, cost_i, i)$.
   - Under-staffing handling: Same metadata and non-aborting return as Greedy-Cost.

Both heuristics are registered in `benchzero/solvers/registry.py` under keys `"greedy_cost"` and `"list_balance"`.

---

## 2. Test Verification

Tests in `tests/test_heuristics.py`:
- **SV-10 (Greedy-Cost T0 hand trace)**: PASSED. Exact match with $X = [[1, 1], [1, 0], [0, 0]]$ and $F = (140.0, 2.494438, 0.4, 0.0)$.
- **SV-11 (List-Balance T0 hand trace)**: PASSED. Exact match with $X = [[1, 1], [1, 0], [0, 0]]$ and $F = (140.0, 2.494438, 0.4, 0.0)$.
- **SV-12 (Under-staffing detection)**: PASSED. Verified on purpose-built instance that understaffed tasks are listed in metadata, `status == RunStatus.COMPLETED`, and `feasibility_rate == 0.0`.
- **SV-13 (List-Balance min-load property)**: PASSED. Verified across 20 tiny instances that at each assignment step, the chosen worker has minimal load among eligible workers.
- **SV-14 (Determinism)**: PASSED. Repeated runs on both solvers produce identical decision matrices and objective values.
- **SV-01..SV-06 (Contract tests)**: PASSED for both keys. Verified `SolverResult` attributes, structural validity, objective rescoring identity, telemetry ($t_{\text{wall}} > 0, t_{\text{cpu}} \ge 0$), and `seed=None` contract.

---

## 3. Informational Benchmark: Heuristics on 15 Problem Instances

Evaluated under `configs/experiment.json` ($\lambda=1.0$, $\text{feas\_tol}=10^{-9}$):

| Instance | Solver | Feasible | $f_1$ (Cost) | $f_2$ (Std) | $f_3$ (Shortfall) | $f_4$ (Penalty) | Wall (ms) | Understaffed |
|---|---|---|---|---|---|---|---|---|
| S1 | greedy_cost | True | 612.7 | 5.9692 | 2.8575 | 0.0000e+00 | 0.09 | 0 |
| S1 | list_balance | True | 625.3 | 3.6805 | 2.7208 | 0.0000e+00 | 0.10 | 0 |
| S2 | greedy_cost | True | 596.5 | 5.3006 | 3.3029 | 0.0000e+00 | 0.08 | 0 |
| S2 | list_balance | True | 775.9 | 2.9894 | 2.8243 | 0.0000e+00 | 0.11 | 0 |
| S3 | greedy_cost | True | 1460.9 | 5.6755 | 1.5474 | 0.0000e+00 | 0.17 | 0 |
| S3 | list_balance | True | 2008.2 | 3.0942 | 1.1420 | 0.0000e+00 | 0.44 | 0 |
| S4 | greedy_cost | True | 1843.4 | 7.3399 | 9.0137 | 0.0000e+00 | 0.20 | 0 |
| S4 | list_balance | True | 2663.5 | 3.9036 | 9.2413 | 0.0000e+00 | 0.31 | 0 |
| S5 | greedy_cost | True | 2958.5 | 6.4243 | 10.3717 | 0.0000e+00 | 0.50 | 0 |
| S5 | list_balance | True | 4073.6 | 3.4620 | 10.2459 | 0.0000e+00 | 1.47 | 0 |
| M1 | greedy_cost | True | 4152.9 | 6.0191 | 3.6587 | 0.0000e+00 | 2.17 | 0 |
| M1 | list_balance | True | 5984.9 | 3.1853 | 2.4897 | 0.0000e+00 | 5.28 | 0 |
| M2 | greedy_cost | True | 6185.3 | 7.0654 | 6.1538 | 0.0000e+00 | 1.50 | 0 |
| M2 | list_balance | True | 9090.2 | 3.2084 | 6.2663 | 0.0000e+00 | 5.76 | 0 |
| M3 | greedy_cost | True | 7238.7 | 5.9647 | 4.9026 | 0.0000e+00 | 2.96 | 0 |
| M3 | list_balance | True | 9956.1 | 3.2755 | 5.3191 | 0.0000e+00 | 14.58 | 0 |
| M4 | greedy_cost | True | 8959.6 | 6.7505 | 5.9691 | 0.0000e+00 | 4.08 | 0 |
| M4 | list_balance | True | 12823.9 | 3.2198 | 6.4586 | 0.0000e+00 | 25.21 | 0 |
| M5 | greedy_cost | True | 9565.1 | 6.4326 | 1.3377 | 0.0000e+00 | 3.82 | 0 |
| M5 | list_balance | True | 13499.3 | 3.1372 | 1.5340 | 0.0000e+00 | 20.41 | 0 |
| L1 | greedy_cost | True | 7823.2 | 5.2184 | 0.5768 | 0.0000e+00 | 6.89 | 0 |
| L1 | list_balance | True | 10627.7 | 2.7052 | 0.5052 | 0.0000e+00 | 41.01 | 0 |
| L2 | greedy_cost | True | 10656.4 | 5.7908 | 58.9814 | 0.0000e+00 | 7.25 | 0 |
| L2 | list_balance | True | 14891.9 | 3.1497 | 57.1916 | 0.0000e+00 | 33.92 | 0 |
| L3 | greedy_cost | True | 21238.4 | 6.6766 | 0.7428 | 0.0000e+00 | 14.45 | 0 |
| L3 | list_balance | True | 28341.8 | 3.5545 | 0.5619 | 0.0000e+00 | 139.58 | 0 |
| L4 | greedy_cost | True | 22220.3 | 6.9534 | 3.1975 | 0.0000e+00 | 15.08 | 0 |
| L4 | list_balance | True | 30641.2 | 3.5550 | 3.3033 | 0.0000e+00 | 134.15 | 0 |
| L5 | greedy_cost | True | 23924.8 | 6.7862 | 6.8252 | 0.0000e+00 | 11.24 | 0 |
| L5 | list_balance | True | 32951.6 | 3.4014 | 5.1252 | 0.0000e+00 | 109.01 | 0 |

### Observations:
- Both heuristics found feasible solutions on all 15 benchmark instances.
- Greedy-Cost consistently produced lower cost ($f_1$), while List-Balance consistently achieved significantly lower workload imbalance ($f_2$).
- Runtimes were well under 0.15 seconds even on large instances (L1–L5).

---

## 4. Acceptance Criteria Verification

- **AC-P5-1**: Both `greedy_cost` and `list_balance` registered, all unit and contract tests green, per-instance outcome table recorded. Status: PASSED.

