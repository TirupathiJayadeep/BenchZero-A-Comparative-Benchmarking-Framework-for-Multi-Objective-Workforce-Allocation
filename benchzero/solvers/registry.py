"""Solver registry and factory functions.

See SYSTEM_ARCHITECTURE.md §5 and RESEARCH_SPECIFICATION.md §3.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from benchzero.config import ExperimentConfig
from benchzero.errors import ConfigError

if TYPE_CHECKING:
    from benchzero.solvers.base import SolverAdapter

SOLVER_KEYS: tuple[str, ...] = (
    "milp_eps",
    "cp_lex",
    "greedy_cost",
    "list_balance",
    "nsga2",
    "nsga3",
    "moead",
    "saga",
)

DISPLAY_NAMES: dict[str, str] = {
    "milp_eps": "MIQCP + ε-constraint",
    "cp_lex": "CP model",
    "greedy_cost": "Greedy-Cost",
    "list_balance": "List-Balance",
    "nsga2": "NSGA-II",
    "nsga3": "NSGA-III",
    "moead": "MOEA/D",
    "saga": "SA-GA",
}

# Registry mapping keys to constructor callables
_REGISTRY: dict[str, Callable[[ExperimentConfig], SolverAdapter]] = {}


def register_solver(key: str, factory: Callable[[ExperimentConfig], SolverAdapter]) -> None:
    """Register a solver factory callable under a key."""
    if key not in SOLVER_KEYS:
        raise ValueError(f"Unknown solver key '{key}'; must be one of {SOLVER_KEYS}")
    _REGISTRY[key] = factory


def make_solver(key: str, cfg: ExperimentConfig) -> SolverAdapter:
    """Create a solver adapter instance by registry key.

    Parameters
    ----------
    key : str
        One of SOLVER_KEYS.
    cfg : ExperimentConfig

    Returns
    -------
    SolverAdapter

    Raises
    ------
    ConfigError
        If key is not recognized.
    NotImplementedError
        If key is recognized but the solver module is not yet implemented.
    """
    if key not in SOLVER_KEYS:
        raise ConfigError(
            f"Unknown solver key '{key}'; valid keys are {SOLVER_KEYS}"
        )

    if key in _REGISTRY:
        return _REGISTRY[key](cfg)

    # Lazy-load known solvers as they are implemented
    if key == "greedy_cost":
        from benchzero.solvers.heuristics.greedy_cost import GreedyCostSolver
        return GreedyCostSolver(cfg)
    elif key == "list_balance":
        from benchzero.solvers.heuristics.list_balance import ListBalanceSolver
        return ListBalanceSolver(cfg)
    elif key == "nsga2":
        from benchzero.solvers.meta.nsga2 import NSGA2Solver
        return NSGA2Solver(cfg)
    elif key == "nsga3":
        from benchzero.solvers.meta.nsga3 import NSGA3Solver
        return NSGA3Solver(cfg)
    elif key == "moead":
        from benchzero.solvers.meta.moead import MOEADSolver
        return MOEADSolver(cfg)
    elif key == "saga":
        from benchzero.solvers.meta.saga import SAGASolver
        return SAGASolver(cfg)
    elif key == "milp_eps":
        from benchzero.solvers.exact.milp_eps import MilpEpsSolver
        return MilpEpsSolver(cfg)
    elif key == "cp_lex":
        from benchzero.solvers.exact.cp_lex import CpLexSolver
        return CpLexSolver(cfg)

    raise NotImplementedError(f"Solver '{key}' is recognized but not yet loaded")

