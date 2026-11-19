"""CP Model with Lexicographic Ordering (cp_lex).

Exact solver backend using Google OR-Tools CP-SAT.
Solves the quantized integer model cp_true_std_quantized across 6 permutations
of (F1', V', F3') in 3 stages each (18 stages total) with roll-forward budget,
hint reuse, and safe quantization.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import ortools
from ortools.sat.python import cp_model

from benchzero.config import ExperimentConfig
from benchzero.errors import SolverError
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import (
    Family,
    PointStatus,
    RawSolve,
    RunStatus,
    SolverAdapter,
)
from benchzero.solvers.exact.quantize import (
    QuantizedInstance,
    quantize_instance,
)


def map_cp_status(
    status_code: cp_model.CpSolverStatus,
    elapsed_s: float,
    time_limit_s: float,
) -> PointStatus:
    """Map OR-Tools CP-SAT status code to BenchZero PointStatus.

    Rules per ALGORITHM_DESIGN.md §7.2 and SV-61:
    - OPTIMAL -> PointStatus.OPTIMAL
    - FEASIBLE -> PointStatus.FEASIBLE
    - INFEASIBLE -> PointStatus.INFEASIBLE
    - MODEL_INVALID -> PointStatus.MODEL_INVALID
    - UNKNOWN with elapsed >= 0.95 * time_limit -> PointStatus.TIME_LIMIT
    - UNKNOWN with elapsed < 0.95 * time_limit -> PointStatus.UNKNOWN

    Parameters
    ----------
    status_code : cp_model.CpSolverStatus
    elapsed_s : float
    time_limit_s : float

    Returns
    -------
    PointStatus
    """
    if status_code == cp_model.OPTIMAL:
        return PointStatus.OPTIMAL
    elif status_code == cp_model.FEASIBLE:
        return PointStatus.FEASIBLE
    elif status_code == cp_model.INFEASIBLE:
        return PointStatus.INFEASIBLE
    elif status_code == cp_model.MODEL_INVALID:
        return PointStatus.MODEL_INVALID
    elif status_code == cp_model.UNKNOWN:
        if elapsed_s >= 0.95 * time_limit_s:
            return PointStatus.TIME_LIMIT
        return PointStatus.UNKNOWN
    else:
        return PointStatus.UNKNOWN


def build_cp_base_model(
    q: QuantizedInstance,
) -> tuple[cp_model.CpModel, dict[tuple[int, int], Any], dict[str, Any]]:
    """Build the base integer CP-SAT model for cp_true_std_quantized.

    Parameters
    ----------
    q : QuantizedInstance
        Quantized problem instance.

    Returns
    -------
    tuple[cp_model.CpModel, dict, dict]
        (model, x_vars, obj_vars) where obj_vars maps 'F1', 'V', 'F3' to their CP variables.
    """
    # 64-bit overflow check per SV-58 / ALGORITHM_DESIGN §7.1
    # n * sum(c'_i^2) must be < 2^62
    max_V = int(q.n * np.sum(q.c_prime.astype(object) ** 2))
    if max_V >= (1 << 62):
        raise SolverError("quantized variance overflow")

    model = cp_model.CpModel()
    n, m, K = q.n, q.m, q.K

    # Decision variables x_ij in {0, 1}
    x: dict[tuple[int, int], Any] = {}
    for i in range(n):
        for j in range(m):
            var = model.new_bool_var(f"x_{i}_{j}")
            x[i, j] = var
            # Availability constraint C2
            if q.availability[i, j] == 0:
                model.add(var == 0)

    # Worker loads L_i in [0, c'_i]
    L: list[Any] = []
    for i in range(n):
        cap_i = int(q.c_prime[i])
        L_i = model.new_int_var(0, cap_i, f"L_{i}")
        L.append(L_i)
        # L_i == sum_j h'_j x_ij
        model.add(L_i == sum(int(q.h_prime[j]) * x[i, j] for j in range(m)))

    # Task staffing constraint C3: sum_i x_ij >= r_j
    for j in range(m):
        req_j = int(q.r[j])
        model.add(sum(x[i, j] for i in range(n)) >= req_j)

    # Task skill shortfalls z_jk >= d'_jk - sum_i s'_ik x_ij
    z: dict[tuple[int, int], Any] = {}
    for j in range(m):
        for k in range(K):
            d_jk = int(q.d_prime[j, k])
            z_jk = model.new_int_var(0, d_jk, f"z_{j}_{k}")
            z[j, k] = z_jk
            model.add(
                z_jk >= d_jk - sum(int(q.s_prime[i, k]) * x[i, j] for i in range(n))
            )

    # True variance formulation: V' = n * sum(L_i^2) - (sum L_i)^2
    # Individual squares sq_i = L_i^2
    sq: list[Any] = []
    for i in range(n):
        cap_i = int(q.c_prime[i])
        sq_i = model.new_int_var(0, cap_i**2, f"sq_{i}")
        sq.append(sq_i)
        model.add_multiplication_equality(sq_i, [L[i], L[i]])

    sum_c_prime = int(np.sum(q.c_prime))
    S1 = model.new_int_var(0, sum_c_prime, "S1")
    model.add(S1 == sum(L))

    S1sq = model.new_int_var(0, sum_c_prime**2, "S1sq")
    model.add_multiplication_equality(S1sq, [S1, S1])

    V = model.new_int_var(0, max_V, "V")
    model.add(V == n * sum(sq) - S1sq)

    # Total cost F1' = sum_{i,j} rho'_i h'_j x_ij
    max_F1 = int(np.sum(q.rho_prime[:, None] * q.h_prime[None, :]))
    F1 = model.new_int_var(0, max_F1, "F1")
    model.add(
        F1
        == sum(
            int(q.rho_prime[i] * q.h_prime[j]) * x[i, j]
            for i in range(n)
            for j in range(m)
        )
    )

    # Total shortfall F3' = sum_{j,k} z_jk
    max_F3 = int(np.sum(q.d_prime))
    F3 = model.new_int_var(0, max_F3, "F3")
    model.add(F3 == sum(z[j, k] for j in range(m) for k in range(K)))

    obj_vars = {"F1": F1, "V": V, "F3": F3}
    return model, x, obj_vars


class CpLexSolver(SolverAdapter):
    """Exact CP-SAT solver with lexicographic ordering (cp_lex).

    Solves the 6 lexicographic permutations of (F1', V', F3') in 3 stages each
    (18 stages total) over the safely quantized model cp_true_std_quantized.
    """

    key: str = "cp_lex"
    family: Family = Family.EXACT

    def _solve(
        self,
        instance: WAPInstance,
        budget_s: float,
        seed: int | None = None,
    ) -> RawSolve:
        """Run CP-SAT lexicographic search over all 6 permutations.

        Parameters
        ----------
        instance : WAPInstance
            Problem instance.
        budget_s : float
            Shared wall-clock time limit across all 18 stages.
        seed : int | None
            Must be None for deterministic exact solvers.

        Returns
        -------
        RawSolve
            Deduplicated candidate solutions, stage records, and metadata.
        """
        # Quantize the instance safely
        q = quantize_instance(instance)

        # All 6 permutations of (F1, V, F3) in fixed lexicographic order
        orders: list[tuple[str, str, str]] = [
            ("F1", "V", "F3"),
            ("F1", "F3", "V"),
            ("V", "F1", "F3"),
            ("V", "F3", "F1"),
            ("F3", "F1", "V"),
            ("F3", "V", "F1"),
        ]

        cp_workers = getattr(self.cfg, "cp_workers", 1)
        cp_random_seed = getattr(self.cfg, "cp_random_seed", 0)

        remaining_budget = float(budget_s)
        stopped_by_time = False
        proven_infeasible_instance = False

        stage_records: list[dict[str, Any]] = []
        points_records: list[dict[str, Any]] = []
        collected_Xs: list[np.ndarray] = []
        last_feasible_X: np.ndarray | None = None

        total_orders = len(orders)

        for order_idx, order in enumerate(orders):
            if remaining_budget <= 0.0:
                stopped_by_time = True
                break

            # Fresh base model for each ordering
            model, x, obj_map = build_cp_base_model(q)

            # Solution hint from previous ordering if available
            if last_feasible_X is not None:
                for i in range(q.n):
                    for j in range(q.m):
                        model.add_hint(x[i, j], int(last_feasible_X[i, j]))

            order_optimal = True
            order_failed = False
            order_wall = 0.0
            solved_vals: dict[str, int] = {}
            last_stage_solver: cp_model.CpSolver | None = None

            for pos in range(3):
                if remaining_budget <= 0.0:
                    stopped_by_time = True
                    order_failed = True
                    break

                stages_left = (total_orders - order_idx - 1) * 3 + (3 - pos)
                tb = max(1.0, remaining_budget / stages_left)

                solver = cp_model.CpSolver()
                solver.parameters.max_time_in_seconds = float(tb)
                solver.parameters.num_workers = int(cp_workers)
                solver.parameters.random_seed = int(cp_random_seed)

                obj_name = order[pos]
                model.minimize(obj_map[obj_name])

                t0 = time.perf_counter()
                raw_status = solver.solve(model)
                elapsed = time.perf_counter() - t0

                remaining_budget -= elapsed
                order_wall += elapsed
                last_stage_solver = solver

                stage_status = map_cp_status(raw_status, elapsed, tb)
                stage_records.append(
                    {
                        "order_index": order_idx,
                        "order": list(order),
                        "stage_index": pos,
                        "obj": obj_name,
                        "status": stage_status.value,
                        "elapsed_s": float(elapsed),
                        "time_limit_s": float(tb),
                    }
                )

                if stage_status == PointStatus.OPTIMAL:
                    val = int(solver.value(obj_map[obj_name]))
                    solved_vals[obj_name] = val
                    model.add(obj_map[obj_name] <= val)
                elif stage_status == PointStatus.FEASIBLE:
                    val = int(solver.value(obj_map[obj_name]))
                    solved_vals[obj_name] = val
                    model.add(obj_map[obj_name] <= val)
                    order_optimal = False
                else:
                    # INFEASIBLE, UNKNOWN, TIME_LIMIT, MODEL_INVALID
                    order_failed = True
                    if stage_status == PointStatus.TIME_LIMIT:
                        stopped_by_time = True
                    if (
                        order_idx == 0
                        and pos == 0
                        and stage_status == PointStatus.INFEASIBLE
                    ):
                        proven_infeasible_instance = True
                    break

            if not order_failed and last_stage_solver is not None:
                # All 3 stages succeeded; extract assignment matrix X
                X_cand = np.zeros((q.n, q.m), dtype=np.int64)
                for i in range(q.n):
                    for j in range(q.m):
                        X_cand[i, j] = int(last_stage_solver.value(x[i, j]))

                last_feasible_X = X_cand
                collected_Xs.append(X_cand)

                point_status = (
                    PointStatus.OPTIMAL if order_optimal else PointStatus.FEASIBLE
                )
                points_records.append(
                    {
                        "point_index": len(points_records),
                        "status": point_status,
                        "f_solved": [
                            solved_vals["F1"],
                            solved_vals["V"],
                            solved_vals["F3"],
                        ],
                        "wall_s": float(order_wall),
                        "order": list(order),
                        "termination": "optimal" if order_optimal else "feasible",
                    }
                )

        # Deduplicate X matrices (at most 6 points returned)
        unique_Xs: list[np.ndarray] = []
        for x_cand in collected_Xs:
            if not any(np.array_equal(x_cand, existing) for existing in unique_Xs):
                unique_Xs.append(x_cand)

        # Derive RunStatus according to ALGORITHM_DESIGN.md §7.2 precedence
        if proven_infeasible_instance:
            status = RunStatus.INFEASIBLE_INSTANCE
            termination_reason = "proven_infeasible"
        elif stopped_by_time:
            status = RunStatus.TIME_LIMIT
            termination_reason = "time_cap"
        elif len(unique_Xs) == 0:
            status = RunStatus.NO_FEASIBLE_FOUND
            termination_reason = "no_feasible_found"
        else:
            status = RunStatus.COMPLETED
            termination_reason = "all_orders_done"

        metadata: dict[str, Any] = {
            "quantization_errors": q.max_abs_rounding_error,
            "cp_workers": int(cp_workers),
            "ortools_version": ortools.__version__,
            "stage_records": stage_records,
            "orders": [list(o) for o in orders],
            "n_stages_attempted": len(stage_records),
        }

        return RawSolve(
            X=unique_Xs,
            status=status,
            evaluations=None,
            termination_reason=termination_reason,
            model="cp_true_std_quantized",
            points=points_records,
            metadata=metadata,
        )

