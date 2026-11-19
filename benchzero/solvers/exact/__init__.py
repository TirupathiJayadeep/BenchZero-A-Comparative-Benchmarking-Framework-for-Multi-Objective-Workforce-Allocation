"""Exact solvers for BenchZero.

Implements:
- MilpEpsSolver (milp_eps): HiGHS MILP with augmented epsilon-constraint on MAD proxy model.
- CpLexSolver (cp_lex): OR-Tools CP-SAT with lexicographic ordering on quantized true-std model.
"""

from benchzero.solvers.exact.cp_lex import (
    CpLexSolver,
    build_cp_base_model,
    map_cp_status,
)
from benchzero.solvers.exact.milp_eps import (
    MilpEpsSolver,
    eval_proxy_objectives,
    map_scipy_status,
)
from benchzero.solvers.exact.quantize import (
    QuantizedInstance,
    compute_quantized_objectives,
    is_quantized_feasible,
    quantize_instance,
)

__all__ = [
    "MilpEpsSolver",
    "map_scipy_status",
    "eval_proxy_objectives",
    "CpLexSolver",
    "map_cp_status",
    "build_cp_base_model",
    "QuantizedInstance",
    "quantize_instance",
    "compute_quantized_objectives",
    "is_quantized_feasible",
]
