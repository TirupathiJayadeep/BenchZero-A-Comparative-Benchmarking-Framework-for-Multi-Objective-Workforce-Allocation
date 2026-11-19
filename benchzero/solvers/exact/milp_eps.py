"""MILP + augmented epsilon-constraint exact solver (milp_eps).

See ALGORITHM_DESIGN.md §6 and MATHEMATICAL_MODEL.md §8.1, §8.3.
Solves the linear MAD proxy model:
- Model name: "milp_mad_proxy"
- Backend: scipy.optimize.milp (HiGHS)
- Objective: min f1 / r1 - delta * (s2 / r2 + s3 / r3) with delta = eps_delta (1e-3)
- Constraints M1..M6 per MM §8.1
- Payoff table (F1, MAD, F3 proxy)
- Roll-forward budget allocation
- PointStatus mapping and per-point records
"""

from __future__ import annotations

import os
import time

import numpy as np
import scipy
from scipy.optimize import LinearConstraint, milp
from scipy.sparse import coo_matrix

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import (
    Family,
    PointStatus,
    RawSolve,
    RunStatus,
    SolverAdapter,
)


def map_scipy_status(res) -> tuple[PointStatus, str]:
    """Map scipy.optimize.milp result to PointStatus and termination reason.

    See ALGORITHM_DESIGN.md §6.2.
    """
    st = res.status
    if st == 0:
        gap = getattr(res, "mip_gap", None)
        if gap is None:
            if getattr(res, "success", False):
                return PointStatus.OPTIMAL, "optimal"
            else:
                return PointStatus.FEASIBLE, "success_false"
        elif gap <= 1e-6:
            return PointStatus.OPTIMAL, "optimal"
        else:
            return PointStatus.FEASIBLE, "mip_gap_incumbent"
    elif st == 1:
        if getattr(res, "x", None) is not None:
            return PointStatus.FEASIBLE, "time_limit"
        else:
            return PointStatus.TIME_LIMIT, "time_limit"
    elif st == 2:
        return PointStatus.INFEASIBLE, "infeasible"
    elif st == 3:
        return PointStatus.MODEL_INVALID, "model_invalid"
    else:
        return PointStatus.UNKNOWN, "unknown"


def eval_proxy_objectives(
    instance: WAPInstance, X: np.ndarray
) -> tuple[float, float, float]:
    """Evaluate proxy objectives (f1, MAD, f3) on binary matrix X."""
    f1 = float(np.sum(instance.cost[:, None] * instance.duration[None, :] * X))

    loads = X.astype(np.float64) @ instance.duration
    mean_load = float(np.mean(loads))
    mad = float(np.mean(np.abs(loads - mean_load)))

    shortfall = 0.0
    for j in range(instance.m):
        for k in range(instance.K):
            supply = float(np.sum(instance.skills[:, k] * X[:, j]))
            shortfall += max(0.0, float(instance.demand[j, k]) - supply)

    return f1, mad, shortfall


class MilpEpsSolver(SolverAdapter):
    """MILP with augmented epsilon-constraint solver."""

    key = "milp_eps"
    display_name = "MILP + ε-constraint"
    family = Family.EXACT

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        cfg = self.cfg
        n, m, K = instance.n, instance.m, instance.K

        # Variable vector order: [x (n*m), d+ (n), d- (n), z (m*K), s2, s3]
        num_vars = n * m + 2 * n + m * K + 2
        integrality = np.zeros(num_vars)
        integrality[: n * m] = 1  # x is binary

        lb = np.zeros(num_vars)
        ub = np.full(num_vars, np.inf)
        for i in range(n):
            for j in range(m):
                idx = i * m + j
                ub[idx] = 1.0 if instance.availability[i, j] else 0.0

        # Constraints M1..M6: rows = n (M1) + m (M2) + n (M3) + m*K (M4) + 1 (M5) + 1 (M6)
        total_rows = n + m + n + m * K + 2
        row_ind: list[int] = []
        col_ind: list[int] = []
        data_vals: list[float] = []
        c_lb = np.empty(total_rows, dtype=np.float64)
        c_ub = np.empty(total_rows, dtype=np.float64)

        row = 0
        # M1: capacity: sum_j h_j x_ij <= c_i
        for i in range(n):
            for j in range(m):
                row_ind.append(row)
                col_ind.append(i * m + j)
                data_vals.append(float(instance.duration[j]))
            c_lb[row] = -np.inf
            c_ub[row] = instance.capacity[i]
            row += 1

        # M2: staffing: sum_i x_ij >= r_j
        for j in range(m):
            for i in range(n):
                row_ind.append(row)
                col_ind.append(i * m + j)
                data_vals.append(1.0)
            c_lb[row] = instance.staffing[j]
            c_ub[row] = np.inf
            row += 1

        # M3: MAD: sum_j h_j x_ij - (1/n) sum_{i', j} h_j x_{i'j} - d+_i + d-_i = 0
        base_m3_block = np.tile(-instance.duration / n, n)
        for i in range(n):
            m3_row_coeffs = base_m3_block.copy()
            m3_row_coeffs[i * m : (i + 1) * m] += instance.duration
            row_ind.extend([row] * (n * m))
            col_ind.extend(range(n * m))
            data_vals.extend(m3_row_coeffs)

            # d+_i (coeff -1.0)
            row_ind.append(row)
            col_ind.append(n * m + i)
            data_vals.append(-1.0)

            # d-_i (coeff +1.0)
            row_ind.append(row)
            col_ind.append(n * m + n + i)
            data_vals.append(1.0)

            c_lb[row] = 0.0
            c_ub[row] = 0.0
            row += 1

        # M4: shortfall: z_jk + sum_i s_ik x_ij >= d_jk
        for j in range(m):
            for k in range(K):
                for i in range(n):
                    row_ind.append(row)
                    col_ind.append(i * m + j)
                    data_vals.append(float(instance.skills[i, k]))
                row_ind.append(row)
                col_ind.append(n * m + 2 * n + j * K + k)
                data_vals.append(1.0)
                c_lb[row] = instance.demand[j, k]
                c_ub[row] = np.inf
                row += 1

        # M5: (1/n) sum_i (d+_i + d-_i) + s2 = eps2
        m5_row = row
        for i in range(n):
            row_ind.append(m5_row)
            col_ind.append(n * m + i)
            data_vals.append(1.0 / n)

            row_ind.append(m5_row)
            col_ind.append(n * m + n + i)
            data_vals.append(1.0 / n)

        row_ind.append(m5_row)
        col_ind.append(n * m + 2 * n + m * K)
        data_vals.append(1.0)
        c_lb[m5_row] = 0.0
        c_ub[m5_row] = np.inf
        row += 1

        # M6: sum_{j, k} z_jk + s3 = eps3
        m6_row = row
        for j in range(m):
            for k in range(K):
                row_ind.append(m6_row)
                col_ind.append(n * m + 2 * n + j * K + k)
                data_vals.append(1.0)

        row_ind.append(m6_row)
        col_ind.append(n * m + 2 * n + m * K + 1)
        data_vals.append(1.0)
        c_lb[m6_row] = 0.0
        c_ub[m6_row] = np.inf
        row += 1

        A_csr = coo_matrix(
            (data_vals, (row_ind, col_ind)),
            shape=(total_rows, num_vars),
            dtype=np.float64,
        ).tocsr()

        # Step 1: Payoff table solves
        t_start = time.perf_counter()
        payoff_total_budget = cfg.payoff_fraction * budget_s
        payoff_time_each = max(0.1, payoff_total_budget / 3.0)

        # Objective vectors for payoff solves
        c_f1 = np.zeros(num_vars)
        for i in range(n):
            for j in range(m):
                c_f1[i * m + j] = instance.cost[i] * instance.duration[j]

        c_mad = np.zeros(num_vars)
        c_mad[n * m : n * m + 2 * n] = 1.0 / n

        c_f3 = np.zeros(num_vars)
        c_f3[n * m + 2 * n : n * m + 2 * n + m * K] = 1.0

        payoff_objs = [("f1", c_f1), ("mad", c_mad), ("f3", c_f3)]
        payoff_rows: list[tuple[float, float, float]] = []
        points_records: list[dict] = []
        point_idx = 0

        # Unconstrained M5/M6 for payoff table
        c_lb_payoff = c_lb.copy()
        c_ub_payoff = c_ub.copy()
        c_lb_payoff[m5_row] = 0.0
        c_ub_payoff[m5_row] = np.inf
        c_lb_payoff[m6_row] = 0.0
        c_ub_payoff[m6_row] = np.inf

        X_collected: list[np.ndarray] = []

        for name, c_vec in payoff_objs:
            t0_sub = time.perf_counter()
            res = milp(
                c=c_vec,
                constraints=LinearConstraint(A_csr, c_lb_payoff, c_ub_payoff),
                integrality=integrality,
                bounds=(lb, ub),
                options={
                    "time_limit": payoff_time_each,
                    "mip_rel_gap": cfg.mip_rel_gap,
                },
            )
            wall_sub = time.perf_counter() - t0_sub
            st, term = map_scipy_status(res)

            record = {
                "point_id": f"payoff_{name}",
                "status": st.value,
                "objective": float(res.fun) if getattr(res, "fun", None) is not None else None,
                "dual_bound": (
                    float(getattr(res, "mip_dual_bound"))
                    if getattr(res, "mip_dual_bound", None) is not None
                    else None
                ),
                "mip_gap": (
                    float(getattr(res, "mip_gap"))
                    if getattr(res, "mip_gap", None) is not None
                    else None
                ),
                "wall_s": float(wall_sub),
                "eps": None,
                "order": None,
                "termination": term,
            }
            points_records.append(record)

            if st == PointStatus.INFEASIBLE:
                return RawSolve(
                    X=[],
                    status=RunStatus.INFEASIBLE_INSTANCE,
                    evaluations=None,
                    termination_reason="payoff_infeasible",
                    model="milp_mad_proxy",
                    points=points_records,
                )

            if getattr(res, "x", None) is None:
                status = (
                    RunStatus.TIME_LIMIT
                    if st == PointStatus.TIME_LIMIT
                    else RunStatus.NO_FEASIBLE_FOUND
                )
                return RawSolve(
                    X=[],
                    status=status,
                    evaluations=None,
                    termination_reason=f"payoff_failed:{name}",
                    model="milp_mad_proxy",
                    points=points_records,
                )

            X_sol = (res.x[: n * m] > 0.5).reshape(n, m)
            X_collected.append(X_sol)
            proxy_vals = eval_proxy_objectives(instance, X_sol)
            payoff_rows.append(proxy_vals)

        # Step 2: Ideal, nadir, ranges
        payoff_mat = np.array(payoff_rows)  # shape (3, 3)
        ideal = np.array([payoff_mat[0, 0], payoff_mat[1, 1], payoff_mat[2, 2]])
        nadir = np.max(payoff_mat, axis=0)
        ranges = nadir - ideal

        # Division guards per MM §8.3
        r1 = float(ranges[0]) if ranges[0] >= 1e-9 else 1.0
        r2 = float(ranges[1]) if ranges[1] >= 1e-9 else 1.0
        r3 = float(ranges[2]) if ranges[2] >= 1e-9 else 1.0

        g = cfg.eps_grid_size
        if ranges[1] < 1e-9:
            grid_2 = [ideal[1]]
        else:
            grid_2 = [
                float(ideal[1] + (t / (g - 1)) * ranges[1]) for t in range(g)
            ]

        if ranges[2] < 1e-9:
            grid_3 = [ideal[2]]
        else:
            grid_3 = [
                float(ideal[2] + (t / (g - 1)) * ranges[2]) for t in range(g)
            ]

        grid_points = [(e2, e3) for e2 in grid_2 for e3 in grid_3]

        # Step 3: Augmented objective
        c_aug = np.zeros(num_vars)
        for i in range(n):
            for j in range(m):
                c_aug[i * m + j] = (instance.cost[i] * instance.duration[j]) / r1
        c_aug[n * m + 2 * n + m * K] = -cfg.eps_delta / r2  # s2
        c_aug[n * m + 2 * n + m * K + 1] = -cfg.eps_delta / r3  # s3

        # Step 4: Grid sweep with roll-forward budget
        elapsed = time.perf_counter() - t_start
        remaining = budget_s - elapsed
        stopped_by_time = False

        c_lb_grid = c_lb.copy()
        c_ub_grid = c_ub.copy()

        for idx, (e2, e3) in enumerate(grid_points):
            if remaining <= 0:
                stopped_by_time = True
                points_records.append(
                    {
                        "point_id": f"pt_{point_idx}",
                        "status": PointStatus.TIME_LIMIT.value,
                        "objective": None,
                        "dual_bound": None,
                        "mip_gap": None,
                        "wall_s": 0.0,
                        "eps": [float(e2), float(e3)],
                        "order": None,
                        "termination": "budget_exhausted_before_start",
                    }
                )
                point_idx += 1
                continue

            tb = max(1.0, remaining / (len(grid_points) - idx))

            c_lb_grid[m5_row] = e2
            c_ub_grid[m5_row] = e2
            c_lb_grid[m6_row] = e3
            c_ub_grid[m6_row] = e3

            t0_solve = time.perf_counter()
            res = milp(
                c=c_aug,
                constraints=LinearConstraint(A_csr, c_lb_grid, c_ub_grid),
                integrality=integrality,
                bounds=(lb, ub),
                options={
                    "time_limit": tb,
                    "mip_rel_gap": cfg.mip_rel_gap,
                },
            )
            wall_sub = time.perf_counter() - t0_solve
            remaining -= wall_sub

            st, term = map_scipy_status(res)
            points_records.append(
                {
                    "point_id": f"pt_{point_idx}",
                    "status": st.value,
                    "objective": float(res.fun) if getattr(res, "fun", None) is not None else None,
                    "dual_bound": (
                        float(getattr(res, "mip_dual_bound"))
                        if getattr(res, "mip_dual_bound", None) is not None
                        else None
                    ),
                    "mip_gap": (
                        float(getattr(res, "mip_gap"))
                        if getattr(res, "mip_gap", None) is not None
                        else None
                    ),
                    "wall_s": float(wall_sub),
                    "eps": [float(e2), float(e3)],
                    "order": None,
                    "termination": term,
                }
            )
            point_idx += 1

            if getattr(res, "x", None) is not None:
                X_sol = (res.x[: n * m] > 0.5).reshape(n, m)
                X_collected.append(X_sol)

        # Deduplicate X matrices
        unique_Xs: list[np.ndarray] = []
        for x_cand in X_collected:
            if not any(np.array_equal(x_cand, existing) for existing in unique_Xs):
                unique_Xs.append(x_cand)

        # RunStatus derivation per ALGORITHM_DESIGN §6.3
        if stopped_by_time:
            termination_reason = "time_cap"
            status = RunStatus.TIME_LIMIT
        elif len(unique_Xs) == 0:
            termination_reason = "no_solution"
            status = RunStatus.NO_FEASIBLE_FOUND
        else:
            termination_reason = "all_points_done"
            status = RunStatus.COMPLETED

        metadata = {
            "payoff": payoff_rows,
            "ranges": [r1, r2, r3],
            "grid_size": len(grid_points),
            "solver_threads_note": f"HiGHS automatic multi-threading (os.cpu_count = {os.cpu_count()})",
            "scipy_version": scipy.__version__,
        }

        return RawSolve(
            X=unique_Xs,
            status=status,
            evaluations=None,
            termination_reason=termination_reason,
            model="milp_mad_proxy",
            points=points_records,
            metadata=metadata,
        )
