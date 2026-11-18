"""
Greedy-Cost heuristic solver.

Assigns workers to tasks greedily: for each task (largest demand first),
assign the r_j cheapest available workers with enough remaining capacity.

Returns a single feasible point (not a front).
"""

from __future__ import annotations

import time
from typing import Optional

import numpy as np

from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import SolverAdapter, ParetoSet


class GreedyCostSolver(SolverAdapter):
    """Cheapest-feasible-worker-first assignment heuristic."""

    @property
    def name(self) -> str:
        return "Greedy-Cost"

    @property
    def family(self) -> str:
        return "heuristic"

    def solve(self, instance: WAPInstance, budget_seconds: float,
              seed: Optional[int] = None) -> ParetoSet:
        t0 = time.perf_counter()

        X = np.zeros((instance.n, instance.m), dtype=float)
        remaining_cap = instance.capacity.copy()

        # Sort tasks by total demand (highest first)
        task_priority = np.argsort(-np.sum(instance.demand, axis=1))

        for j in task_priority:
            # Find eligible workers: available and have capacity
            eligible = np.where(
                instance.availability[:, j] & (remaining_cap >= instance.duration[j])
            )[0]

            if len(eligible) == 0:
                continue

            # Sort eligible by cost (cheapest first)
            cost_order = np.argsort(instance.cost[eligible])
            eligible_sorted = eligible[cost_order]

            # Assign up to r_j workers
            n_assign = min(instance.staffing[j], len(eligible_sorted))
            for idx in range(n_assign):
                i = eligible_sorted[idx]
                X[i, j] = 1.0
                remaining_cap[i] -= instance.duration[j]

        runtime = time.perf_counter() - t0
        return self.make_result(
            instance=instance,
            Xs=[X],
            status="completed",
            runtime=runtime,
            evaluations=1,
            notes="Single greedy assignment",
        )
