"""Greedy-Cost constructive heuristic solver.

See ALGORITHM_DESIGN.md §3 and RESEARCH_SPECIFICATION.md §3.
Cheapest-feasible-worker-first heuristic. Deterministic.
Sorts tasks by total demand descending (ties by task index ascending),
and assigns up to r_j cheapest available workers with remaining capacity.
"""

from __future__ import annotations

import numpy as np

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import Family, RawSolve, RunStatus, SolverAdapter


class GreedyCostSolver(SolverAdapter):
    """Cheapest-feasible-worker-first constructive heuristic."""

    key = "greedy_cost"
    display_name = "Greedy-Cost"
    family = Family.HEURISTIC

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        n = instance.n
        m = instance.m
        X = np.zeros((n, m), dtype=bool)
        rem = instance.capacity.copy()

        # Sort tasks by (total demand Σ_k d_jk descending, j ascending)
        # Total demand for task j is Σ_k d_jk
        total_demand = np.sum(instance.demand, axis=1)
        task_order = sorted(range(m), key=lambda j: (-float(total_demand[j]), j))

        understaffed_tasks: list[int] = []

        for j in task_order:
            h_j = instance.duration[j]
            r_j = instance.staffing[j]

            # Eligible workers: A[i, j] is True and rem[i] >= h_j - 1e-12
            eligible = [
                i for i in range(n)
                if instance.availability[i, j] and (rem[i] >= h_j - 1e-12)
            ]

            # Sort eligible by (cost ascending, i ascending)
            eligible.sort(key=lambda i: (float(instance.cost[i]), i))

            take_count = min(r_j, len(eligible))
            take = eligible[:take_count]

            for i in take:
                X[i, j] = True
                rem[i] -= h_j

            if len(take) < r_j:
                understaffed_tasks.append(j)

        return RawSolve(
            X=[X],
            status=RunStatus.COMPLETED,
            evaluations=1,
            termination_reason="heuristic_complete",
            metadata={"understaffed_tasks": understaffed_tasks},
        )

