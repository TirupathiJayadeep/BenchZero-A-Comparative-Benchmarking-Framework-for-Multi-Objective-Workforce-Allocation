"""Exact 3D slice-based Hypervolume (HV) and Relative HV.

See PARETO_METRICS.md §4 and DECISION_REGISTER.md D7.
Computes the exact Lebesgue measure in 3D using slice decomposition:
HV(A; r) = lambda( Union_{a in A} [a, r] ) with reference point r.
Default reference point in normalized space: r = (1.1, 1.1, 1.1).
Relative HV: HV_rel(A) = HV(A_norm; r) / HV(R_norm; r) in [0, 1].
"""

from __future__ import annotations

import numpy as np


def hv_2d(P: np.ndarray, r12: np.ndarray) -> float:
    """Exact 2D hypervolume for points P dominated by reference point r12.

    Parameters
    ----------
    P : np.ndarray, shape (k, 2)
    r12 : np.ndarray, shape (2,)

    Returns
    -------
    float >= 0
    """
    if len(P) == 0:
        return 0.0

    # Sort P by column 0 ascending
    order = np.argsort(P[:, 0])
    P_sorted = P[order]

    # Running minimum along column 1
    ymin = np.minimum.accumulate(P_sorted[:, 1])

    xnext = np.empty(len(P_sorted), dtype=np.float64)
    xnext[:-1] = P_sorted[1:, 0]
    xnext[-1] = r12[0]

    return float(np.sum((xnext - P_sorted[:, 0]) * (r12[1] - ymin)))


def hv_3d(P: np.ndarray, r: np.ndarray | None = None) -> float:
    """Exact 3D hypervolume for points P dominated by reference point r.

    Points not strictly dominating the reference point (i.e. having any coordinate >= r_k)
    contribute zero volume and are filtered out per PARETO_METRICS §4.

    Parameters
    ----------
    P : np.ndarray, shape (N, 3)
    r : np.ndarray, shape (3,), optional
        Reference point; defaults to (1.1, 1.1, 1.1).

    Returns
    -------
    float >= 0
    """
    if r is None:
        r = np.array([1.1, 1.1, 1.1], dtype=np.float64)
    else:
        r = np.asarray(r, dtype=np.float64)

    P = np.asarray(P, dtype=np.float64)
    if len(P) == 0:
        return 0.0

    if P.ndim != 2 or P.shape[1] != 3:
        raise ValueError(f"Points P must have shape (N, 3), got {P.shape}")

    # Keep only points where all coordinates are strictly less than reference point
    mask = np.all(P < r, axis=1)
    P_filtered = P[mask]
    if len(P_filtered) == 0:
        return 0.0

    zs = np.unique(P_filtered[:, 2])
    vol = 0.0
    for idx, z in enumerate(zs):
        znext = zs[idx + 1] if idx + 1 < len(zs) else r[2]
        active = P_filtered[P_filtered[:, 2] <= z][:, :2]
        vol += hv_2d(active, r[:2]) * (znext - z)

    return float(vol)


def relative_hv(
    A_norm: np.ndarray,
    R_norm: np.ndarray,
    ref: np.ndarray | None = None,
) -> float:
    """Compute Relative Hypervolume HV_rel(A) in [0, 1].

    HV_rel(A) = HV(A_norm; ref) / HV(R_norm; ref).

    Parameters
    ----------
    A_norm : np.ndarray, shape (N, 3)
        Normalized points of solver front A.
    R_norm : np.ndarray, shape (P, 3)
        Normalized points of empirical reference front R.
    ref : np.ndarray, shape (3,), optional
        Reference point; defaults to (1.1, 1.1, 1.1).

    Returns
    -------
    float in [0, 1]
    """
    if len(A_norm) == 0:
        return 0.0

    hv_r = hv_3d(R_norm, ref)
    if hv_r <= 1e-12:
        return 0.0

    hv_a = hv_3d(A_norm, ref)
    return min(1.0, max(0.0, float(hv_a / hv_r)))

