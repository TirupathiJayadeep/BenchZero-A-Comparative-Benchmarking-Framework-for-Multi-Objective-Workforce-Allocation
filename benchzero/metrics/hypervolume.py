"""Exact 4D (and 3D/2D) Hypervolume (HV) and Relative HV.

See PARETO_METRICS.md §4 and Phase 2 Decision F1.
Computes the exact Lebesgue measure in 4D using moocore/pymoo exact HV
(or slice decomposition onto exact 3D HV), with reference point r.
Default reference point in normalized 4D space: r = (1.1, 1.1, 1.1, 1.1).
Relative HV: HV_rel(A) = HV(A_norm; r) / HV(R_norm; r) in [0, 1].
"""

from __future__ import annotations

import numpy as np
from pymoo.indicators.hv import HV as _PymooHV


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


def hv_4d(P: np.ndarray, r: np.ndarray | None = None) -> float:
    """Exact 4D hypervolume for points P strictly dominated by reference point r.

    Points with any coordinate >= r_k contribute zero volume and are filtered out.
    Delegates exact 4D Lebesgue volume computation to pymoo.indicators.hv.HV
    (backed by moocore exact HV) for high performance on large fronts.

    Parameters
    ----------
    P : np.ndarray, shape (N, 4)
    r : np.ndarray, shape (4,), optional
        Reference point; defaults to (1.1, 1.1, 1.1, 1.1).

    Returns
    -------
    float >= 0
    """
    if r is None:
        r = np.array([1.1, 1.1, 1.1, 1.1], dtype=np.float64)
    else:
        r = np.asarray(r, dtype=np.float64)
        if r.shape != (4,):
            raise ValueError(f"Reference point r must have shape (4,), got {r.shape}")

    P = np.asarray(P, dtype=np.float64)
    if len(P) == 0:
        return 0.0

    if P.ndim != 2 or P.shape[1] != 4:
        raise ValueError(f"Points P must have shape (N, 4), got {P.shape}")

    mask = np.all(P < r, axis=1)
    P_filtered = P[mask]
    if len(P_filtered) == 0:
        return 0.0

    return float(_PymooHV(ref_point=r)(P_filtered))


def relative_hv(
    A_norm: np.ndarray,
    R_norm: np.ndarray,
    ref: np.ndarray | None = None,
) -> float:
    """Compute Relative Hypervolume HV_rel(A) in [0, 1] for 4D (or 3D) fronts.

    HV_rel(A) = HV(A_norm; ref) / HV(R_norm; ref).

    Parameters
    ----------
    A_norm : np.ndarray, shape (N, 4) or (N, 3)
        Normalized points of solver front A.
    R_norm : np.ndarray, shape (P, 4) or (P, 3)
        Normalized points of empirical reference front R.
    ref : np.ndarray, optional
        Reference point; defaults to (1.1, ..., 1.1) matching R_norm dimension.

    Returns
    -------
    float in [0, 1]
    """
    if len(A_norm) == 0 or len(R_norm) == 0:
        return 0.0

    R_arr = np.asarray(R_norm, dtype=np.float64)
    A_arr = np.asarray(A_norm, dtype=np.float64)
    if R_arr.ndim != 2 or A_arr.ndim != 2 or R_arr.shape[1] != A_arr.shape[1]:
        raise ValueError(f"Shape mismatch between A_norm {A_arr.shape} and R_norm {R_arr.shape}")

    dim = R_arr.shape[1]
    hv_fn = hv_4d if dim == 4 else hv_3d
    hv_r = hv_fn(R_arr, ref)
    if hv_r <= 1e-12:
        return 0.0

    hv_a = hv_fn(A_arr, ref)
    return min(1.0, max(0.0, float(hv_a / hv_r)))

