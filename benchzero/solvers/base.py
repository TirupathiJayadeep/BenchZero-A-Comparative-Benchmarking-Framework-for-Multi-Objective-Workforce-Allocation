"""
Abstract base class for all BenchZero solver adapters.

Every solver — exact, heuristic, or metaheuristic — implements this interface.
The adapter layer always rescores solutions with the shared objective code,
so solver-internal objective values are never trusted.
"""

from __future__ import annotations

import dataclasses
import time
from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

from benchzero.instance.instance import WAPInstance
from benchzero.instance.objectives import evaluate, is_feasible, evaluate_batch
from benchzero.instance.pareto import non_dominated_filter


@dataclasses.dataclass
class ParetoSet:
    """Result of a solver run.

    Attributes
    ----------
    F : np.ndarray, shape (N, 4)
        Objective vectors [f1, f2, f3, f4] for each solution.
    X : list[np.ndarray]
        Decision matrices, each shape (n, m).
    status : str
        "completed", "timeout", "infeasible", or "error".
    runtime : float
        Wall-clock time in seconds.
    evaluations : int
        Number of objective evaluations performed.
    feasible_fraction : float
        Fraction of returned solutions with f4 = 0.
    notes : str
        Solver-specific notes (e.g. gap for exact solvers).
    """
    F: np.ndarray
    X: list[np.ndarray]
    status: str
    runtime: float
    evaluations: int
    feasible_fraction: float
    notes: str = ""

    @property
    def size(self) -> int:
        return len(self.X)

    @property
    def feasible_F(self) -> np.ndarray:
        """Return objective vectors for feasible solutions only (f4 = 0)."""
        mask = self.F[:, 3] == 0.0
        return self.F[mask]

    @property
    def indicator_F(self) -> np.ndarray:
        """Return (f1, f2, f3) for feasible, non-dominated solutions.
        
        This is the objective space used for quality indicators.
        """
        feas = self.feasible_F
        if len(feas) == 0:
            return np.empty((0, 3))
        F3 = feas[:, :3]
        mask = non_dominated_filter(F3)
        return F3[mask]


class SolverAdapter(ABC):
    """Abstract interface for all BenchZero solvers.

    Every solver implements solve() which returns a ParetoSet.
    The base class provides rescore() to ensure objective values
    are computed with the shared code (never trust solver internals).
    """

    @abstractmethod
    def solve(self, instance: WAPInstance, budget_seconds: float,
              seed: Optional[int] = None) -> ParetoSet:
        """Run the solver on the given instance.

        Parameters
        ----------
        instance : WAPInstance
            The problem instance.
        budget_seconds : float
            Maximum wall-clock time in seconds.
        seed : int, optional
            Random seed for stochastic solvers.

        Returns
        -------
        ParetoSet
            The solver's result, with objectives rescored.
        """
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable solver name."""
        ...

    @property
    @abstractmethod
    def family(self) -> str:
        """Solver family: 'exact', 'heuristic', or 'metaheuristic'."""
        ...

    @staticmethod
    def rescore(instance: WAPInstance, Xs: list[np.ndarray]) -> np.ndarray:
        """Rescore decision matrices with the shared objective functions.

        This is called automatically by the adapter — solvers should use
        this instead of their own objective computation for the final result.
        """
        if len(Xs) == 0:
            return np.empty((0, 4))
        Xs_batch = np.array(Xs)
        return evaluate_batch(instance, Xs_batch)

    @staticmethod
    def make_result(instance: WAPInstance, Xs: list[np.ndarray],
                    status: str, runtime: float, evaluations: int,
                    notes: str = "") -> ParetoSet:
        """Build a ParetoSet from raw decision matrices.

        Rescores, computes feasibility, and filters duplicates.
        """
        if len(Xs) == 0:
            return ParetoSet(
                F=np.empty((0, 4)),
                X=[],
                status=status,
                runtime=runtime,
                evaluations=evaluations,
                feasible_fraction=0.0,
                notes=notes,
            )

        F = SolverAdapter.rescore(instance, Xs)
        n_feasible = np.sum(F[:, 3] == 0.0)
        feas_frac = float(n_feasible / len(F)) if len(F) > 0 else 0.0

        return ParetoSet(
            F=F,
            X=Xs,
            status=status,
            runtime=runtime,
            evaluations=evaluations,
            feasible_fraction=feas_frac,
            notes=notes,
        )
