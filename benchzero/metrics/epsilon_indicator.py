"""Additive Epsilon Indicator (eps_plus).

See PARETO_METRICS.md §6 and DECISION_REGISTER.md D4 / Phase 2 F1.
I_{eps+}(A; R) = max_{z in R} min_{a in A} max_{k in {1,2,3,4}} (a_k - z_k)
Computed in 4D normalized space. Lower is better; value <= 0 means A weakly dominates R.
If A is empty, returns float('nan').
"""

from __future__ import annotations

import numpy as np


def eps_plus(A_norm: np.ndarray, R_norm: np.ndarray) -> float:
    """Compute additive epsilon indicator I_{eps+}(A; R) in 4D normalized space.

    Parameters
    ----------
    A_norm : np.ndarray, shape (N, 4)
    R_norm : np.ndarray, shape (P, 4)

    Returns
    -------
    float or float('nan')
    """
    A = np.asarray(A_norm, dtype=np.float64)
    R = np.asarray(R_norm, dtype=np.float64)

    if len(A) == 0:
        return float("nan")
    if len(R) == 0:
        return 0.0

    if A.ndim != 2 or A.shape[1] != 4:
        raise ValueError(f"A_norm must have shape (N, 4), got {A.shape}")
    if R.ndim != 2 or R.shape[1] != 4:
        raise ValueError(f"R_norm must have shape (P, 4), got {R.shape}")

    # Coordinate-wise difference: shape (|R|, |A|, 4)
    diff = A[None, :, :] - R[:, None, :]
    # max across coordinates k in {1, 2, 3, 4}
    max_k = np.max(diff, axis=-1)  # shape (|R|, |A|)
    # min over points a in A
    min_a = np.min(max_k, axis=1)  # shape (|R|,)
    # max over reference points z in R
    return float(np.max(min_a))

