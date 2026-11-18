"""BenchZero Pareto quality indicators and metrics.

Implements:
- Normalizer: empirical reference front normalization into [0, 1]^3.
- build_reference_front: empirical reference front construction.
- hv_3d, hv_2d, relative_hv: exact slice-based 3D hypervolume.
- igd_plus: modified inverted generational distance.
- eps_plus: additive epsilon indicator.
- spread_3d: generalized 3D spread.
- RunSummary, compute_metrics_table, aggregate_by_instance_solver: pure metric pipelines.
"""

from benchzero.metrics.compute import (
    RunSummary,
    aggregate_by_instance_solver,
    compute_metrics_table,
)
from benchzero.metrics.epsilon_indicator import eps_plus
from benchzero.metrics.hypervolume import hv_2d, hv_3d, relative_hv
from benchzero.metrics.igd_plus import igd_plus
from benchzero.metrics.normalization import Normalizer
from benchzero.metrics.reference_front import build_reference_front
from benchzero.metrics.spread import spread_3d

__all__ = [
    "Normalizer",
    "build_reference_front",
    "hv_2d",
    "hv_3d",
    "relative_hv",
    "igd_plus",
    "eps_plus",
    "spread_3d",
    "RunSummary",
    "compute_metrics_table",
    "aggregate_by_instance_solver",
]

