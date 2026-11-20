# Phase 10 Implementation Report — CP Model with Lexicographic Ordering (`cp_lex`)

## 1. Executive Summary

Phase 10 implements the exact constraint programming solver `cp_lex` using Google OR-Tools CP-SAT (`ortools.sat.python.cp_model`) with safe integer quantization and 6-permutation lexicographic multi-stage optimization per `ALGORITHM_DESIGN.md` §7 and `MATHEMATICAL_MODEL.md` §8.2.

All 8 solvers of the BenchZero benchmarking framework are now fully implemented:
1. `greedy_cost` (Heuristic)
2. `list_balance` (Heuristic)
3. `nsga2` (Metaheuristic)
4. `nsga3` (Metaheuristic)
5. `moead` (Metaheuristic)
6. `saga` (Metaheuristic)
7. `milp_eps` (Exact)
8. `cp_lex` (Exact)

---

## 2. Key Implementations

### 2.1 Safe Integer Quantization (`benchzero/solvers/exact/quantize.py`)
- **Rounding Rules** (`MATHEMATICAL_MODEL.md` §8.2):
  - Task duration: $h'_j = \lceil 100 \cdot h_j - 10^{-9} \rceil$ (round UP, centi-hours)
  - Worker capacity: $c'_i = \lfloor 100 \cdot c_i + 10^{-9} \rfloor$ (round DOWN, centi-hours)
  - Worker cost: $\rho'_i = \text{round}(100 \cdot \rho_i)$ (nearest, cents/hour)
  - Worker skills: $s'_{ik} = \text{round}(1000 \cdot s_{ik})$ (nearest)
  - Task skill demands: $d'_{jk} = \text{round}(1000 \cdot d_{jk})$ (nearest)
  - Staffing $r_j$ and availability $A_{ij}$ unchanged.
- **Safety Property** (U-21):
  - Because $h'_j \ge 100 h_j$ and $c'_i \le 100 c_i$, any integer assignment $X$ feasible for the quantized instance is guaranteed feasible for the continuous instance ($f_4 \le 10^{-9}$). 1,000 random assignments verified with 0 violations.
- **Variance Identity** (U-22):
  - $V' = n \sum_i (L'_i)^2 - (\sum_i L'_i)^2 \equiv n^2 \cdot \text{Var}(L', \text{ddof}=0)$.
  - Minimizing $V'$ directly minimizes the true standard deviation of the quantized loads.
- **Telemetry**: Absolute rounding errors tracked in `max_abs_rounding_error` metadata.

### 2.2 CP-SAT Lexicographic Solver (`benchzero/solvers/exact/cp_lex.py`)
- **Model Construction**:
  - $x_{ij} \in \{0, 1\}$ with availability enforcement $x_{ij} = 0$ for $A_{ij} = 0$.
  - Worker load: $L'_i = \sum_j h'_j x_{ij} \in [0, c'_i]$.
  - Task staffing: $\sum_i x_{ij} \ge r_j$.
  - Skill shortfalls: $z'_{jk} \ge d'_{jk} - \sum_i s'_{ik} x_{ij}, \quad z'_{jk} \in [0, d'_{jk}]$.
  - Quadratic variance: $sq_i = (L'_i)^2$ via `AddMultiplicationEquality`; $S_1 = \sum L'_i$; $S_{1,\text{sq}} = S_1^2$; $V' = n \sum sq_i - S_{1,\text{sq}}$.
  - 64-bit overflow guard: asserts $n \sum_i (c'_i)^2 < 2^{62}$, raising `SolverError("quantized variance overflow")` otherwise.
- **Multi-Stage Lexicographic Search**:
  - 6 permutations of $(F'_1, V', F'_3) \times 3$ stages $= 18$ stages total.
  - Roll-forward budget: $t_b = \max(1.0, \text{remaining} / \text{stages\_left})$.
  - Solution hinting: last feasible solution fed as initial hint to subsequent orderings.
  - Incumbent bounding: optimal or feasible bounds added as constraints for subsequent stages.
- **Status Mapping & Precedence** (SV-61, SV-62):
  - CP-SAT `OPTIMAL` $\to$ `PointStatus.OPTIMAL`
  - CP-SAT `FEASIBLE` $\to$ `PointStatus.FEASIBLE`
  - CP-SAT `INFEASIBLE` $\to$ `PointStatus.INFEASIBLE`
  - CP-SAT `MODEL_INVALID` $\to$ `PointStatus.MODEL_INVALID`
  - CP-SAT `UNKNOWN` $\to$ `PointStatus.TIME_LIMIT` if $\ge 0.95 \times \text{limit}$ else `PointStatus.UNKNOWN`
  - RunStatus: `INFEASIBLE_INSTANCE` (if first stage infeasible) $>$ `TIME_LIMIT` (if shared budget exhausted) $>$ `NO_FEASIBLE_FOUND` (if all stages attempted without solution) $>$ `COMPLETED`.

---

## 3. Empirical Verification: M1 Run (AC-P10-3)

Execution telemetry for `cp_lex` on instance M1 with budget $T = 120$ s:

| Metric | Measured Value | Requirement |
|---|---|---|
| Total Wall-Clock Time | **122.42 s** | $\le 120 + 10 = 130$ s |
| RunStatus | `RunStatus.TIME_LIMIT` | Valid status |
| Exceptions | None | Clean exit |
| Stages Attempted | 13 | Monitored |
| Stage `feasible` count | 5 | Valid telemetry |
| Stage `time_limit` count | 6 | Valid telemetry |
| Stage `optimal` count | 2 | Valid telemetry |
| Model ID | `cp_true_std_quantized` | Specified model name |
| Solver Threads | 1 worker (`cp_workers=1`) | Determinism verified |

---

## 4. Test Matrix & Acceptance Criteria

| ID | Test Description | Status |
|---|---|---|
| **U-20** | Quantization rules (ceil/floor/nearest) and specified examples ($3.456 \to 346$, $17.999 \to 1799$) | **PASSED** |
| **U-21** | Quantization safety (1,000 random assignments, quantized-feasible $\implies$ original-feasible) | **PASSED** |
| **U-22** | Exact integer variance identity $V' = n^2 \cdot \text{Var}(L, \text{ddof}=0)$ | **PASSED** |
| **SV-54** | CP-lex exact integer match with brute-force lexicographic minimum on T0 for all 6 orders | **PASSED** |
| **SV-55** | CP-lex solutions are non-dominated by any brute-force quantized vector (Pareto-optimal) | **PASSED** |
| **SV-56** | Returns at most 6 distinct points after deduplication ($\le 6$) | **PASSED** |
| **SV-57** | Determinism: two runs on T0 with `cp_workers=1` produce identical $X$ lists | **PASSED** |
| **SV-58** | 64-bit overflow guard raises `SolverError` when $n \sum (c')^2 \ge 2^{62}$ | **PASSED** |
| **SV-61** | CP-SAT status mapping for OPTIMAL, FEASIBLE, INFEASIBLE, MODEL_INVALID, TIME_LIMIT | **PASSED** |
| **SV-62** | Run-level status derivation precedence | **PASSED** |
| **SV-70** | Truly infeasible instance $\to$ `INFEASIBLE_INSTANCE`, empty $X$ | **PASSED** |
| **SV-71** | Minimal instance ($n=1, m=1, r=1$) $\to$ single solution, front size 1 | **PASSED** |
| **SV-72** | Zero range instance (identical workers, single task) $\to$ no division by zero | **PASSED** |
| **SV-73** | Tight staffing ($r_j =$ available workers) $\to$ all workers assigned | **PASSED** |
| **SV-74** | Zero demand ($K=1, d=0$) $\to f_3 \equiv 0$ | **PASSED** |
| **SV-75** | Exact capacity boundary ($c = \sum h$) $\to f_4 = 0$ | **PASSED** |
| **SV-36** | Exact budget overshoot guard ($t_{\text{wall}} \le \text{budget} + 10$ s) | **PASSED** |

**Phase 10 Gate Status: FULLY SATISFIED (AC-P10-1, AC-P10-2, AC-P10-3 PASS).**

