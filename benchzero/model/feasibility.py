"""Feasibility checking and structural validation for workforce allocation solutions.

See MATHEMATICAL_MODEL.md §4–5 and §10.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from benchzero.errors import StructuralViolationError
from benchzero.instance.instance import WAPInstance


def check_structure(instance: WAPInstance, X: np.ndarray) -> None:
    """Validate structural constraints C2 (availability) and C4 (integrality).

    A matrix violating C2 or C4 represents a programming bug, not an optimization
    suboptimality, and raises StructuralViolationError.

    Parameters
    ----------
    instance : WAPInstance
        The problem instance.
    X : np.ndarray
        Decision matrix, shape (n, m).

    Raises
    ------
    StructuralViolationError
        If X has wrong shape, non-binary entries, or non-zero assignment
        where availability A_ij is False.
    """
    if X.shape != (instance.n, instance.m):
        raise StructuralViolationError(
            f"Solution shape {X.shape} does not match instance shape "
            f"({instance.n}, {instance.m})"
        )

    # Integrality check (C4): values must be 0 or 1
    # Check if boolean or integers/floats equal to 0 or 1
    if X.dtype != bool:
        if not np.all((X == 0) | (X == 1)):
            raise StructuralViolationError(
                "Solution matrix contains non-binary entries (C4 violation)"
            )

    # Availability check (C2): x_ij = 0 where A_ij = False
    avail_mask = instance.availability.astype(bool)
    if np.any(X[~avail_mask] != 0):
        n_avail_viol = int(np.sum(X[~avail_mask] != 0))
        raise StructuralViolationError(
            f"Solution matrix contains {n_avail_viol} assignments to unavailable "
            f"worker-task pairs (C2 violation)"
        )


def f4_components(instance: WAPInstance, X: np.ndarray) -> tuple[float, float]:
    """Compute raw unnormalized under-staffing U(X) and capacity overflow V(X) per Eq. (5).

    U(X) = Σ_j max(0, r_j − Σ_i x_ij)         (headcount shortfall)
    V(X) = Σ_i max(0, L_i(X) − c_i)            (work-hour overflow)

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m)

    Returns
    -------
    tuple[float, float]
        (U, V)
    """
    # 1. Under-staffing U(X) in raw worker counts
    assigned_workers = np.sum(X, axis=0)  # (m,)
    staffing_shortfall = np.maximum(0.0, instance.staffing - assigned_workers)
    U = float(np.sum(staffing_shortfall))

    # 2. Capacity overflow V(X) in raw work-hours
    loads = X.astype(np.float64) @ instance.duration  # (n,)
    capacity_overflow = np.maximum(0.0, loads - instance.capacity)
    V = float(np.sum(capacity_overflow))

    return U, V


def is_feasible(
    instance: WAPInstance,
    X: np.ndarray,
    lam: float = 1.0,
    tol: float = 1e-9,
) -> bool:
    """Check if a solution is feasible (C1–C4 satisfied).

    Evaluates structural constraints (C2, C4) and numerical feasibility:
    f4(X) = U(X) + λ V(X) <= tol.

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m)
    lam : float, default 1.0
        Constraint penalty weight.
    tol : float, default 1e-9
        Feasibility tolerance.

    Returns
    -------
    bool
        True iff solution is feasible.
    """
    check_structure(instance, X)
    U, V = f4_components(instance, X)
    f4 = U + lam * V
    return f4 <= tol


def feasibility_report(
    instance: WAPInstance,
    X: np.ndarray,
    lam: float = 1.0,
    tol: float = 1e-9,
) -> dict[str, Any]:
    """Generate detailed feasibility diagnostics for a solution.

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m)
    lam : float, default 1.0
    tol : float, default 1e-9

    Returns
    -------
    dict[str, Any]
        Breakdown of U, V, f4, and violation counts.
    """
    # Check structure but catch violation for reporting
    try:
        check_structure(instance, X)
        structural_ok = True
    except StructuralViolationError:
        structural_ok = False

    U, V = f4_components(instance, X)
    f4 = U + lam * V
    feasible = structural_ok and (f4 <= tol)

    loads = X.astype(np.float64) @ instance.duration
    assigned_workers = np.sum(X, axis=0)

    cap_violations = np.maximum(0.0, loads - instance.capacity)
    staff_violations = np.maximum(0.0, instance.staffing - assigned_workers)
    avail_violations = int(np.sum(X[~instance.availability.astype(bool)] != 0))

    return {
        "is_feasible": feasible,
        "f4": f4,
        "U": U,
        "V": V,
        "structural_valid": structural_ok,
        "n_capacity_violations": int(np.sum(cap_violations > 0)),
        "total_capacity_overflow": float(np.sum(cap_violations)),
        "n_staffing_violations": int(np.sum(staff_violations > 0)),
        "total_staffing_shortfall": float(np.sum(staff_violations)),
        "n_availability_violations": avail_violations,
        "max_worker_load": float(np.max(loads)),
    }

