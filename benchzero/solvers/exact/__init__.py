"""Exact solvers for BenchZero.

Implements:
- MilpEpsSolver (milp_eps): HiGHS MILP with augmented epsilon-constraint on MAD proxy model.
- CpLexSolver (cp_lex): OR-Tools CP-SAT with lexicographic ordering on quantized true-std model.
"""

from benchzero.solvers.exact.milp_eps import (
    MilpEpsSolver,
    eval_proxy_objectives,
    map_scipy_status,
)

__all__ = [
    "MilpEpsSolver",
    "map_scipy_status",
    "eval_proxy_objectives",
]
