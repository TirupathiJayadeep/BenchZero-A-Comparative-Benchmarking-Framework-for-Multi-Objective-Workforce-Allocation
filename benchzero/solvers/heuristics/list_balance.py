"""List-Balance constructive heuristic solver.

See ALGORITHM_DESIGN.md §4 and RESEARCH_SPECIFICATION.md §3.
Priority-rule list scheduling that minimizes running workload variance. Deterministic.
Sorts tasks by (h_j · r_j descending, j ascending), and for each required staffing unit,
assigns the currently least-loaded eligible worker (broken by cost ascending, worker index ascending).
"""

from __future__ import annotations

import numpy as np

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import Family, RawSolve, RunStatus, SolverAdapter


class ListBalanceSolver(SolverAdapter):
    """List scheduling minimizing running workload variance."""

    key = "list_balance"
    display_name = "List-Balance"
    family = Family.HEURISTIC

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        n = instance.n
        m = instance.m
        X = np.zeros((n, m), dtype=bool)
        load = np.zeros(n, dtype=np.float64)

        # Sort tasks by (h_j · r_j descending, j ascending)
        workloads = instance.duration * instance.staffing
        task_order = sorted(range(m), key=lambda j: (-float(workloads[j]), j))

        understaffed_tasks: list[int] = []

        for j in task_order:
            h_j = instance.duration[j]
            r_j = instance.staffing[j]
            assigned_count = 0

            for _ in range(r_j):
                eligible = [
                    i for i in range(n)
                    if instance.availability[i, j]
                    and not X[i, j]
                    and (load[i] + h_j <= instance.capacity[i] + 1e-12)
                ]

                if not eligible:
                    break

                # Lexicographic tie-break: (load[i] ascending, cost[i] ascending, i ascending)
                best_i = min(
                    eligible,
                    key=lambda i: (float(load[i]), float(instance.cost[i]), i),
                )

                X[best_i, j] = True
                load[best_i] += h_j
                assigned_count += 1

            if assigned_count < r_j:
                understaffed_tasks.append(j)

        return RawSolve(
            X=[X],
            status=RunStatus.COMPLETED,
            evaluations=1,
            termination_reason="heuristic_complete",
            metadata={"understaffed_tasks": understaffed_tasks},
        )

