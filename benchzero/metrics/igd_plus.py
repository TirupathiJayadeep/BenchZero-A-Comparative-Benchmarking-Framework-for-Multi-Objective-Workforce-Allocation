"""Modified Inverted Generational Distance (IGD+).

See PARETO_METRICS.md §5 and DECISION_REGISTER.md D4 / Phase 2 F1.
d+(a, z) = ||max(a - z, 0)||_2
IGD+(A; R) = (1 / |R|) * sum_{z in R} min_{a in A} d+(a, z)
Computed in 4D normalized space. Lower is better.
If A is empty, returns float('nan').
"""

from __future__ import annotations

import numpy as np


def igd_plus(A_norm: np.ndarray, R_norm: np.ndarray) -> float:
    """Compute IGD+(A; R) in 4D normalized objective space.

    Parameters
    ----------
    A_norm : np.ndarray, shape (N, 4)
    R_norm : np.ndarray, shape (P, 4)

    Returns
    -------
    float >= 0 or float('nan')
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

    # Broadcasted difference: shape (|R|, |A|, 4)
    # d+(a, z) = ||max(a - z, 0)||_2
    diff = np.maximum(A[None, :, :] - R[:, None, :], 0.0)
    dists = np.sqrt(np.sum(diff ** 2, axis=-1))  # shape (|R|, |A|)
    min_dists = np.min(dists, axis=1)  # shape (|R|,)

    return float(np.mean(min_dists))

