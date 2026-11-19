"""Metaheuristic solvers and shared infrastructure for BenchZero.

Implements:
- NSGA2Solver (nsga2)
- NSGA3Solver (nsga3)
- MOEADSolver (moead)
- SAGASolver (saga)
- Shared operators, problem definition, decoding, archive callback, running normalizer
"""

from benchzero.solvers.meta.common import (
    ArchiveCallback,
    RunningNormalizer,
    WAPProblem,
    better,
    decode_population,
    decode_single,
    make_operators,
)
from benchzero.solvers.meta.nsga2 import NSGA2Solver

__all__ = [
    "ArchiveCallback",
    "RunningNormalizer",
    "WAPProblem",
    "better",
    "decode_population",
    "decode_single",
    "make_operators",
    "NSGA2Solver",
]

