"""Exact MIQCP / SOCP + augmented epsilon-constraint solver (milp_eps).

See BenchZero.docx Section 3–4 and Phase 2 Decisions F2, F4, F5.A, A2:
- Model name: "exact_miqcp_eps"
- Backend: PySCIPOpt (SCIP single-threaded MIQCP/SOCP solver)
- Objectives (all exact):
  * f1 = sum_{i,j} rho_i h_j x_{ij}  (linear)
  * f2 = sqrt((1/n) sum_i (L_i - L_bar)^2)  via SOC constraint sum d_i^2 <= n f2^2
  * f3 = sum_{i,j} x_{ij} sum_k max(0, d_jk - s_ik)  (linear per Eq. 4)
  * f4 = 0 enforced by hard constraints C1 (capacity), C2 (availability), C3 (staffing), C4 (binary)
- Single-threaded enforcement: parallel/maxnthreads=1, lp/threads=1, timing/clocktype=2
- Payoff table (f1, f2, f3) + 2D augmented epsilon-constraint grid sweep over (f2, f3)
- Shared roll-forward wall-clock budget across payoff and grid stages
"""

from __future__ import annotations

import os
import time
from typing import Any

import numpy as np
import pyscipopt
from pyscipopt import Model, quicksum

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate, evaluate_batch, pair_skill_shortfall_matrix
from benchzero.pareto.dominance import non_dominated_mask
from benchzero.solvers.base import (
    Family,
    PointStatus,
    RawSolve,
    RunStatus,
    SolverAdapter,
)

MODEL_NAME = "exact_miqcp_eps"
SCIP_RANDOM_SEED_SHIFT = 0


def map_scip_status(
    model: Model,
    mip_rel_gap: float = 1e-6,
) -> tuple[PointStatus, str]:
    """Map PySCIPOpt solve status to BenchZero PointStatus and termination reason."""
    st = str(model.getStatus()).lower()
    has_sol = model.getNSols() > 0

    if st in ("optimal", "gaplimit"):
        try:
            gap = float(model.getGap())
        except Exception:
            gap = 0.0
        if gap <= mip_rel_gap + 1e-12:
            return PointStatus.OPTIMAL, "optimal"
        return PointStatus.FEASIBLE, "mip_gap_incumbent" if st == "optimal" else st

    if st in ("timelimit", "bestsollimit"):
        if has_sol:
            return PointStatus.FEASIBLE, "time_limit"
        return PointStatus.TIME_LIMIT, "time_limit"

    if st in ("infeasible", "inforunbd"):
        return PointStatus.INFEASIBLE, "infeasible"

    if has_sol:
        return PointStatus.FEASIBLE, st

    return PointStatus.UNKNOWN, st


def map_scipy_status(res) -> tuple[PointStatus, str]:
    """Legacy SciPy status mapper retained for unit-test backward compatibility."""
    st = res.status
    if st == 0:
        gap = getattr(res, "mip_gap", None)
        if gap is None:
            if getattr(res, "success", False):
                return PointStatus.OPTIMAL, "optimal"
            return PointStatus.FEASIBLE, "success_false"
        if gap <= 1e-6:
            return PointStatus.OPTIMAL, "optimal"
        return PointStatus.FEASIBLE, "mip_gap_incumbent"
    if st == 1:
        if getattr(res, "x", None) is not None:
            return PointStatus.FEASIBLE, "time_limit"
        return PointStatus.TIME_LIMIT, "time_limit"
    if st == 2:
        return PointStatus.INFEASIBLE, "infeasible"
    if st == 3:
        return PointStatus.MODEL_INVALID, "model_invalid"
    return PointStatus.UNKNOWN, "unknown"


def eval_exact_3d(instance: WAPInstance, X: np.ndarray) -> tuple[float, float, float]:
    """Evaluate exact (f1, f2, f3) on binary matrix X using canonical model objectives."""
    f4 = evaluate(instance, X.astype(bool), lam=1.0)
    return float(f4[0]), float(f4[1]), float(f4[2])


def _build_scip_base_model(
    instance: WAPInstance,
    shortfall_mat: np.ndarray,
    cfg: ExperimentConfig,
    time_limit_s: float,
) -> tuple[Model, dict[tuple[int, int], Any], dict[str, Any]]:
    """Build single-threaded SCIP MIQCP/SOCP base model with hard constraints C1–C4."""
    n, m = instance.n, instance.m
    model = Model("benchzero_exact_miqcp_eps")
    model.hideOutput()
    model.setParam("parallel/maxnthreads", 1)
    model.setParam("lp/threads", 1)
    model.setParam("timing/clocktype", 2)  # Wall-clock limit
    model.setParam("randomization/randomseedshift", SCIP_RANDOM_SEED_SHIFT)
    model.setParam("limits/time", float(max(0.05, time_limit_s)))
    model.setParam("limits/gap", float(cfg.mip_rel_gap))

    # Binary assignment variables x[i, j] with hard availability C2
    x: dict[tuple[int, int], Any] = {}
    for i in range(n):
        for j in range(m):
            ub_ij = 1.0 if instance.availability[i, j] else 0.0
            x[i, j] = model.addVar(
                lb=0.0, ub=ub_ij, vtype="B", name=f"x_{i}_{j}"
            )

    # Worker loads L_i in [0, c_i] (hard capacity C1)
    L = [
        model.addVar(
            lb=0.0, ub=float(instance.capacity[i]), vtype="C", name=f"L_{i}"
        )
        for i in range(n)
    ]
    for i in range(n):
        model.addCons(
            L[i] == quicksum(float(instance.duration[j]) * x[i, j] for j in range(m)),
            name=f"load_{i}",
        )

    # Hard staffing constraint C3: sum_i x_ij >= r_j
    for j in range(m):
        model.addCons(
            quicksum(x[i, j] for i in range(n)) >= int(instance.staffing[j]),
            name=f"staff_{j}",
        )

    # Mean workload and centered deviations d_i = L_i - L_bar
    max_cap = float(np.max(instance.capacity)) if n > 0 else 0.0
    L_bar = model.addVar(lb=0.0, ub=max_cap, vtype="C", name="L_bar")
    model.addCons(float(n) * L_bar == quicksum(L[i] for i in range(n)), name="mean_load")

    d = [
        model.addVar(
            lb=-max_cap, ub=float(instance.capacity[i]), vtype="C", name=f"d_{i}"
        )
        for i in range(n)
    ]
    for i in range(n):
        model.addCons(d[i] == L[i] - L_bar, name=f"dev_{i}")

    # Objectives f1, f2 (exact std dev SOC), f3 (Eq. 4 per-assignment shortfall)
    max_f1 = float(np.sum(instance.cost[:, None] * instance.duration[None, :]))
    f1_var = model.addVar(lb=0.0, ub=max_f1, vtype="C", name="f1")
    model.addCons(
        f1_var
        == quicksum(
            float(instance.cost[i] * instance.duration[j]) * x[i, j]
            for i in range(n)
            for j in range(m)
        ),
        name="def_f1",
    )

    f2_var = model.addVar(lb=0.0, ub=max_cap, vtype="C", name="f2")
    model.addCons(
        quicksum(d[i] * d[i] for i in range(n)) <= float(n) * f2_var * f2_var,
        name="def_f2_soc",
    )

    max_f3 = float(np.sum(shortfall_mat))
    f3_var = model.addVar(lb=0.0, ub=max_f3, vtype="C", name="f3")
    model.addCons(
        f3_var
        == quicksum(
            float(shortfall_mat[i, j]) * x[i, j]
            for i in range(n)
            for j in range(m)
            if shortfall_mat[i, j] > 0.0
        ),
        name="def_f3",
    )

    return model, x, {"f1": f1_var, "f2": f2_var, "f3": f3_var}


def _extract_x_matrix(model: Model, x: dict[tuple[int, int], Any], n: int, m: int) -> np.ndarray | None:
    if model.getNSols() <= 0:
        return None
    sol = model.getBestSol()
    X_sol = np.zeros((n, m), dtype=bool)
    for i in range(n):
        for j in range(m):
            if model.getSolVal(sol, x[i, j]) > 0.5:
                X_sol[i, j] = True
    return X_sol


def _read_scip_bounds(model: Model) -> tuple[float | None, float | None, float | None]:
    has_sol = model.getNSols() > 0
    obj_val = float(model.getObjVal()) if has_sol else None
    try:
        dual_val = float(model.getDualbound())
        if not np.isfinite(dual_val):
            dual_val = None
    except Exception:
        dual_val = None
    try:
        gap_val = float(model.getGap()) if has_sol else None
        if gap_val is not None and not np.isfinite(gap_val):
            gap_val = None
    except Exception:
        gap_val = None
    return obj_val, dual_val, gap_val


class MilpEpsSolver(SolverAdapter):
    """Exact MIQCP / SOCP solver with augmented epsilon-constraint grid."""

    key = "milp_eps"
    display_name = "MIQCP + ε-constraint"
    family = Family.EXACT

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        cfg = self.cfg
        n, m = instance.n, instance.m
        shortfall_mat = pair_skill_shortfall_matrix(instance)

        t_start = time.perf_counter()
        payoff_total_budget = cfg.payoff_fraction * float(budget_s)
        payoff_time_each = max(0.1, payoff_total_budget / 3.0)

        payoff_objs = ["f1", "f2", "f3"]
        payoff_rows: list[tuple[float, float, float]] = []
        points_records: list[dict[str, Any]] = []
        X_collected: list[np.ndarray] = []

        for obj_idx, name in enumerate(payoff_objs):
            remaining_payoff = float(budget_s) - (time.perf_counter() - t_start)
            tb = min(payoff_time_each, max(0.05, remaining_payoff))
            model, x, obj_vars = _build_scip_base_model(instance, shortfall_mat, cfg, tb)
            model.setObjective(obj_vars[name], "minimize")

            t0_sub = time.perf_counter()
            model.optimize()
            wall_sub = time.perf_counter() - t0_sub

            st, term = map_scip_status(model, mip_rel_gap=cfg.mip_rel_gap)
            obj_val, dual_val, gap_val = _read_scip_bounds(model)

            if st == PointStatus.TIME_LIMIT or term == "time_limit":
                stopped_by_time = True

            points_records.append(
                {
                    "point_id": f"payoff_{name}",
                    "status": st.value,
                    "objective": obj_val,
                    "dual_bound": dual_val,
                    "mip_gap": gap_val,
                    "wall_s": float(wall_sub),
                    "eps": None,
                    "order": None,
                    "termination": term,
                }
            )

            if st == PointStatus.INFEASIBLE:
                return RawSolve(
                    X=[],
                    status=RunStatus.INFEASIBLE_INSTANCE,
                    evaluations=None,
                    termination_reason="payoff_infeasible",
                    model=MODEL_NAME,
                    points=points_records,
                )

            X_sol = _extract_x_matrix(model, x, n, m)
            if X_sol is None:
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
                    model=MODEL_NAME,
                    points=points_records,
                )

            X_collected.append(X_sol)
            payoff_rows.append(eval_exact_3d(instance, X_sol))

        # Step 2: Ideal, nadir, ranges from exact payoff matrix
        payoff_mat = np.array(payoff_rows, dtype=np.float64)
        ideal = np.array([payoff_mat[0, 0], payoff_mat[1, 1], payoff_mat[2, 2]])
        nadir = np.max(payoff_mat, axis=0)
        ranges = nadir - ideal

        r1 = float(ranges[0]) if ranges[0] >= 1e-9 else 1.0
        r2 = float(ranges[1]) if ranges[1] >= 1e-9 else 1.0
        r3 = float(ranges[2]) if ranges[2] >= 1e-9 else 1.0

        g = cfg.eps_grid_size
        if ranges[1] < 1e-9 or g <= 1:
            grid_2 = [float(ideal[1])]
        else:
            grid_2 = [
                float(ideal[1] + (t / (g - 1)) * ranges[1]) for t in range(g)
            ]

        if ranges[2] < 1e-9 or g <= 1:
            grid_3 = [float(ideal[2])]
        else:
            grid_3 = [
                float(ideal[2] + (t / (g - 1)) * ranges[2]) for t in range(g)
            ]

        grid_points = [(e2, e3) for e2 in grid_2 for e3 in grid_3]

        # Step 3: Grid sweep with shared roll-forward wall-clock budget
        eps_tol = 1e-7
        point_idx = 0
        stopped_by_time = False

        for idx, (e2, e3) in enumerate(grid_points):
            remaining = float(budget_s) - (time.perf_counter() - t_start)
            if remaining <= 0.0:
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

            subproblems_left = len(grid_points) - idx
            tb = min(remaining, max(0.25, remaining / subproblems_left))

            model, x, obj_vars = _build_scip_base_model(instance, shortfall_mat, cfg, tb)
            s2 = model.addVar(lb=0.0, vtype="C", name="s2")
            s3 = model.addVar(lb=0.0, vtype="C", name="s3")

            model.addCons(obj_vars["f2"] + s2 == float(e2) + eps_tol, name="eps_f2")
            model.addCons(obj_vars["f3"] + s3 == float(e3) + eps_tol, name="eps_f3")

            model.setObjective(
                (obj_vars["f1"] / r1) - float(cfg.eps_delta) * (s2 / r2 + s3 / r3),
                "minimize",
            )

            t0_solve = time.perf_counter()
            model.optimize()
            wall_sub = time.perf_counter() - t0_solve

            st, term = map_scip_status(model, mip_rel_gap=cfg.mip_rel_gap)
            obj_val, dual_val, gap_val = _read_scip_bounds(model)

            if st == PointStatus.TIME_LIMIT or term == "time_limit":
                stopped_by_time = True

            points_records.append(
                {
                    "point_id": f"pt_{point_idx}",
                    "status": st.value,
                    "objective": obj_val,
                    "dual_bound": dual_val,
                    "mip_gap": gap_val,
                    "wall_s": float(wall_sub),
                    "eps": [float(e2), float(e3)],
                    "order": None,
                    "termination": term,
                }
            )
            point_idx += 1

            X_sol = _extract_x_matrix(model, x, n, m)
            if X_sol is not None:
                X_collected.append(X_sol)

        # Deduplicate X matrices preserving discovery order and keep Pareto non-dominated set
        unique_Xs: list[np.ndarray] = []
        for x_cand in X_collected:
            if not any(np.array_equal(x_cand, existing) for existing in unique_Xs):
                unique_Xs.append(x_cand)

        if len(unique_Xs) > 1:
            F_cand = evaluate_batch(
                instance, np.array(unique_Xs, dtype=bool), lam=cfg.lambda_penalty
            )
            nd_mask = non_dominated_mask(F_cand, unique=True)
            unique_Xs = [x_u for x_u, keep in zip(unique_Xs, nd_mask) if keep]

        if stopped_by_time:
            termination_reason = "time_cap"
            status = RunStatus.TIME_LIMIT
        elif len(unique_Xs) == 0:
            termination_reason = "no_solution"
            status = RunStatus.NO_FEASIBLE_FOUND
        else:
            termination_reason = "all_points_done"
            status = RunStatus.COMPLETED

        scip_probe = Model()
        try:
            scip_version = str(scip_probe.version())
        finally:
            scip_probe.freeProb()

        metadata = {
            "payoff": payoff_rows,
            "ranges": [r1, r2, r3],
            "grid_size": len(grid_points),
            "solver_threads": 1,
            "parallel_maxnthreads": 1,
            "lp_threads": 1,
            "scip_randomseedshift": SCIP_RANDOM_SEED_SHIFT,
            "solver_threads_note": "SCIP single-threaded (parallel/maxnthreads=1, lp/threads=1, randomseedshift=0)",
            "pyscipopt_version": pyscipopt.__version__,
            "scip_version": scip_version,
            "cpu_count": os.cpu_count(),
        }

        return RawSolve(
            X=unique_Xs,
            status=status,
            evaluations=None,
            termination_reason=termination_reason,
            model=MODEL_NAME,
            points=points_records,
            metadata=metadata,
        )
