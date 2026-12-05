"""Generalized Spread Delta in 4D (and 3D legacy helper).

See PARETO_METRICS.md §7 and DECISION_REGISTER.md D9 / Phase 2 F1.
Measures the extent of spread and uniformity of points along the front:
Delta = (d_f + d_l + sum |delta_i - d_bar|) / (d_f + d_l + (|A| - 1) * d_bar)
Conventions:
  |A| == 1 -> 1.0
  |A| == 0 -> float('nan')
  Denominator == 0 -> 0.0
"""

from __future__ import annotations

import numpy as np


def _spread_nd(A_norm: np.ndarray, R_norm: np.ndarray, dim: int) -> float:
    """Compute generalized spread Delta in normalized space of dimension `dim`."""
    A = np.asarray(A_norm, dtype=np.float64)
    R = np.asarray(R_norm, dtype=np.float64)

    if len(A) == 0:
        return float("nan")
    if len(A) == 1:
        return 1.0
    if len(R) == 0:
        return float("nan")

    if A.ndim != 2 or A.shape[1] != dim:
        raise ValueError(f"A_norm must have shape (N, {dim}), got {A.shape}")
    if R.ndim != 2 or R.shape[1] != dim:
        raise ValueError(f"R_norm must have shape (P, {dim}), got {R.shape}")

    # Lexicographic sort on A
    order_A = np.lexsort(A.T[::-1])
    A_sorted = A[order_A]

    # Lexicographic sort on R to identify extreme points
    order_R = np.lexsort(R.T[::-1])
    R_sorted = R[order_R]

    e_first = R_sorted[0]
    e_last = R_sorted[-1]

    A_first = A_sorted[0]
    A_last = A_sorted[-1]

    d_f = float(np.linalg.norm(A_first - e_first))
    d_l = float(np.linalg.norm(A_last - e_last))

    # Consecutive distances
    diffs = A_sorted[1:] - A_sorted[:-1]
    deltas = np.linalg.norm(diffs, axis=1)
    d_bar = float(np.mean(deltas))

    numerator = d_f + d_l + float(np.sum(np.abs(deltas - d_bar)))
    denominator = d_f + d_l + float((len(A) - 1) * d_bar)

    if denominator < 1e-12:
        return 0.0

    return float(numerator / denominator)


def spread_4d(A_norm: np.ndarray, R_norm: np.ndarray) -> float:
    """Compute 4D generalized spread Delta in normalized space."""
    return _spread_nd(A_norm, R_norm, dim=4)


def spread_3d(A_norm: np.ndarray, R_norm: np.ndarray) -> float:
    """Compute 3D generalized spread Delta in normalized space (legacy helper)."""
    return _spread_nd(A_norm, R_norm, dim=3)

