"""Abstract base class and contracts for all BenchZero solvers.

Every solver — exact, heuristic, or metaheuristic — implements this interface.
See SYSTEM_ARCHITECTURE.md §4.2–4.3, §5 and RESEARCH_SPECIFICATION.md §5.1.
"""

from __future__ import annotations

import dataclasses
import time
import traceback
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Optional

import numpy as np

from benchzero.config import ExperimentConfig
from benchzero.errors import ConfigError, StructuralViolationError
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import check_structure
from benchzero.model.objectives import evaluate_batch
from benchzero.pareto.dominance import non_dominated_set


class Family(str, Enum):
    """Solver family per research specification."""
    EXACT = "exact"
    HEURISTIC = "heuristic"
    METAHEURISTIC = "metaheuristic"


class RunStatus(str, Enum):
    """Status vocabulary for solver runs (SYSTEM_ARCHITECTURE.md §4.2)."""
    COMPLETED = "completed"
    TIME_LIMIT = "time_limit"
    NO_FEASIBLE_FOUND = "no_feasible_found"
    INFEASIBLE_INSTANCE = "infeasible_instance"
    NOT_RUN = "not_run"
    ERROR = "error"


class PointStatus(str, Enum):
    """Status vocabulary for individual exact sub-problems."""
    OPTIMAL = "optimal"
    FEASIBLE = "feasible"
    INFEASIBLE = "infeasible"
    UNKNOWN = "unknown"
    MODEL_INVALID = "model_invalid"
    TIME_LIMIT = "time_limit"


def derive_run_status(
    *,
    has_exception: bool = False,
    is_skipped: bool = False,
    is_proven_infeasible: bool = False,
    stopped_by_limit: bool = False,
    n_feasible: int = 0,
) -> RunStatus:
    """Derive RunStatus according to the single precedence rule (SYSTEM_ARCHITECTURE.md §4.2).

    Precedence order:
    1. An exception => ERROR
    2. A deliberate skip => NOT_RUN
    3. Exact backend proved instance has no feasible assignment => INFEASIBLE_INSTANCE
    4. Stopped by limit (wall-clock cap or exhausted budget) => TIME_LIMIT
       (even if no feasible solution was found)
    5. Ended normally with zero feasible solutions => NO_FEASIBLE_FOUND
    6. Otherwise COMPLETED
    """
    if has_exception:
        return RunStatus.ERROR
    if is_skipped:
        return RunStatus.NOT_RUN
    if is_proven_infeasible:
        return RunStatus.INFEASIBLE_INSTANCE
    if stopped_by_limit:
        return RunStatus.TIME_LIMIT
    if n_feasible == 0:
        return RunStatus.NO_FEASIBLE_FOUND
    return RunStatus.COMPLETED


@dataclasses.dataclass
class RawSolve:
    """Raw result returned by internal _solve implementations."""
    X: list[np.ndarray]
    status: RunStatus
    evaluations: int | None
    termination_reason: str
    model: str | None = None
    points: list[dict] | None = None
    metadata: dict = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class SolverResult:
    """Standardized result of a solver run with shared objective rescoring.

    Attributes
    ----------
    instance_id : str
    solver : str
    family : Family
    seed : int | None
    X : list[np.ndarray]
        Decision matrices, each shape (n, m).
    F : np.ndarray, shape (N, 4)
        Rescored objectives [f1, f2, f3, f4] using shared model code.
    feasible : np.ndarray, shape (N,), dtype bool
        True where f4 <= feas_tol.
    status : RunStatus
    runtime_wall_s : float
    runtime_cpu_s : float
    evaluations : int | None
    termination_reason : str
    model : str | None
    points : list[dict] | None
    metadata : dict
    """
    instance_id: str
    solver: str
    family: Family
    seed: int | None
    X: list[np.ndarray]
    F: np.ndarray
    feasible: np.ndarray
    status: RunStatus
    runtime_wall_s: float
    runtime_cpu_s: float
    evaluations: int | None
    termination_reason: str
    model: str | None = None
    points: list[dict] | None = None
    metadata: dict = dataclasses.field(default_factory=dict)

    @property
    def n_solutions(self) -> int:
        return len(self.X)

    @property
    def n_feasible(self) -> int:
        return int(np.sum(self.feasible)) if len(self.feasible) > 0 else 0

    @property
    def feasible_F4(self) -> np.ndarray:
        """Return (f1, f2, f3, f4) for feasible solutions."""
        if self.n_feasible == 0:
            return np.empty((0, 4), dtype=np.float64)
        return self.F[self.feasible, :4]

    @property
    def front_F4(self) -> np.ndarray:
        """Return non-dominated, deduplicated (f1, f2, f3, f4) of feasible solutions."""
        if self.n_feasible == 0:
            return np.empty((0, 4), dtype=np.float64)
        return non_dominated_set(self.feasible_F4, unique=True)

    @property
    def all_F4(self) -> np.ndarray:
        """Return all returned objective vectors (f1, f2, f3, f4), including penalized fallback."""
        if len(self.F) == 0:
            return np.empty((0, 4), dtype=np.float64)
        return self.F[:, :4]

    @property
    def front_all_F4(self) -> np.ndarray:
        """Return non-dominated, deduplicated 4D front across all returned solutions."""
        if len(self.F) == 0:
            return np.empty((0, 4), dtype=np.float64)
        return non_dominated_set(self.all_F4, unique=True)

    @property
    def feasible_F3(self) -> np.ndarray:
        """Return (f1, f2, f3) for feasible solutions (legacy helper)."""
        if self.n_feasible == 0:
            return np.empty((0, 3), dtype=np.float64)
        return self.F[self.feasible, :3]

    @property
    def front_F3(self) -> np.ndarray:
        """Return non-dominated, deduplicated (f1, f2, f3) of feasible solutions (legacy helper)."""
        if self.n_feasible == 0:
            return np.empty((0, 3), dtype=np.float64)
        return non_dominated_set(self.feasible_F3, unique=True)

    @property
    def feasibility_rate(self) -> float:
        if self.n_solutions == 0:
            return 0.0
        return float(np.mean(self.feasible))


def guarantee_text(
    result: SolverResult,
    point: Optional[dict] = None,
    gap_tol: float = 1e-6,
) -> str:
    """Generate exact guarantee statements per RESEARCH_SPECIFICATION.md §5.1.

    Parameters
    ----------
    result : SolverResult
    point : dict, optional
        A point dictionary from exact solver result.points.
        If provided, returns the point-level guarantee text.
        If None, returns the run-level guarantee text.
    gap_tol : float, default 1e-6
    """
    if result.family in (Family.HEURISTIC, Family.METAHEURISTIC):
        return "no optimality guarantee"

    # Exact family guarantees
    model = result.model or "unspecified_exact_model"

    if point is not None:
        point_id = point.get("point_id", "unknown")
        status = point.get("status")

        if status == PointStatus.OPTIMAL.value or status == PointStatus.OPTIMAL:
            return (
                f"point {point_id}: proven optimal for model {model} "
                f"(relative gap ≤ {gap_tol}); not a statement about the original problem"
            )
        elif status == PointStatus.FEASIBLE.value or status == PointStatus.FEASIBLE:
            gap = point.get("mip_gap", "unknown")
            return f"point {point_id}: feasible for model {model}; optimality not proven (gap {gap})"
        else:
            st_val = status.value if isinstance(status, Enum) else str(status)
            return f"point {point_id}: no solution ({st_val})"

    # Run-level guarantee for exact solver
    points = result.points or []
    n_points = len(points)
    n_optimal = sum(
        1 for p in points
        if p.get("status") in (PointStatus.OPTIMAL.value, PointStatus.OPTIMAL)
    )
    return (
        f"{n_optimal} of {n_points} sub-problems proven optimal for model {model}; "
        f"the point set is a sample of Pareto-optimal points of that model, "
        f"not a proven complete Pareto front"
    )


class SolverAdapter(ABC):
    """Abstract interface for all BenchZero solvers.

    Subclasses implement _solve(). The run() method acts as a template method
    enforcing structural checks, timer captures, and rescoring.
    """
    key: str
    display_name: str
    family: Family

    def __init__(self, cfg: ExperimentConfig):
        self.cfg = cfg

    def run(
        self, instance: WAPInstance, budget_s: float, seed: int | None = None
    ) -> SolverResult:
        """Execute the solver adapter template method.

        Parameters
        ----------
        instance : WAPInstance
        budget_s : float
        seed : int | None

        Returns
        -------
        SolverResult
            With rescored objectives and timing telemetry.
        """
        # Validate seed requirement per SV-05
        if self.family == Family.METAHEURISTIC:
            if seed is None:
                raise ConfigError(
                    f"Solver '{self.key}' is stochastic and requires a seed"
                )
        else:
            if seed is not None:
                raise ConfigError(
                    f"Solver '{self.key}' is deterministic; seed must be None, got {seed}"
                )

        t_wall_start = time.perf_counter()
        t_cpu_start = time.process_time()

        try:
            raw = self._solve(instance, budget_s, seed)
        except Exception as exc:
            t_wall = time.perf_counter() - t_wall_start
            t_cpu = time.process_time() - t_cpu_start
            return SolverResult(
                instance_id=instance.id,
                solver=self.key,
                family=self.family,
                seed=seed,
                X=[],
                F=np.empty((0, 4), dtype=np.float64),
                feasible=np.empty(0, dtype=bool),
                status=RunStatus.ERROR,
                runtime_wall_s=t_wall,
                runtime_cpu_s=t_cpu,
                evaluations=None,
                termination_reason="exception",
                metadata={
                    "exception": str(exc),
                    "traceback": traceback.format_exc(),
                },
            )

        t_wall = time.perf_counter() - t_wall_start
        t_cpu = time.process_time() - t_cpu_start

        # Structural validation on every returned X matrix (SV-09)
        # Raises StructuralViolationError immediately if C2/C4 violated
        for X in raw.X:
            check_structure(instance, X)

        # Rescore all returned solutions using shared objective code
        if len(raw.X) > 0:
            Xs_batch = np.array(raw.X)
            F = evaluate_batch(instance, Xs_batch, lam=self.cfg.lambda_penalty)
            feasible = F[:, 3] <= self.cfg.feas_tol
        else:
            F = np.empty((0, 4), dtype=np.float64)
            feasible = np.empty(0, dtype=bool)

        return SolverResult(
            instance_id=instance.id,
            solver=self.key,
            family=self.family,
            seed=seed,
            X=raw.X,
            F=F,
            feasible=feasible,
            status=raw.status,
            runtime_wall_s=t_wall,
            runtime_cpu_s=t_cpu,
            evaluations=raw.evaluations,
            termination_reason=raw.termination_reason,
            model=raw.model,
            points=raw.points,
            metadata=raw.metadata,
        )

    @abstractmethod
    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        """Solver-specific execution logic."""
        ...
