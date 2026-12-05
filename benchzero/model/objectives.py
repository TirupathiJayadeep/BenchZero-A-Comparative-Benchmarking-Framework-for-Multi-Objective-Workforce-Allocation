"""Objective functions f1–f4 for the Workforce Allocation Problem.

Implements Equations (2)–(5) of BenchZero.docx:
- f1: Total labour cost (linear)
- f2: Workload imbalance (population standard deviation, ddof=0)
- f3: Per-assignment skill mismatch: Σ_{i,j} x_ij ||max(0, d_j − s_i)||_1 (Eq. 4)
- f4: Raw constraint-violation penalty U + λ V (Eq. 5, λ=1.0)

Optimization and Pareto evaluation use the full 4-objective space (f1, f2, f3, f4).
"""

from __future__ import annotations

import numpy as np

from benchzero.errors import StructuralViolationError
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import check_structure, f4_components


def f1_total_cost(instance: WAPInstance, X: np.ndarray) -> float:
    """Total labour cost: Σ_i Σ_j ρ_i · h_j · x_ij.

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}

    Returns
    -------
    float
    """
    check_structure(instance, X)
    loads = X.astype(np.float64) @ instance.duration  # (n,)
    return float(np.sum(loads * instance.cost))


def f2_workload_imbalance(instance: WAPInstance, X: np.ndarray) -> float:
    """Workload imbalance: population standard deviation of per-worker hours.

    f2 = sqrt( (1/n) Σ_i (L_i − L̄)² ) = np.std(loads, ddof=0).

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}

    Returns
    -------
    float
    """
    check_structure(instance, X)
    loads = X.astype(np.float64) @ instance.duration  # (n,)
    return float(np.std(loads, ddof=0))


def pair_skill_shortfall_matrix(instance: WAPInstance) -> np.ndarray:
    """Compute the (n, m) matrix M_ij = ||max(0, d_j − s_i)||_1 for Eq. (4).

    No cross-worker or cross-skill compensation occurs.
    """
    diff = np.maximum(
        0.0,
        instance.demand[np.newaxis, :, :] - instance.skills[:, np.newaxis, :],
    )
    return np.sum(diff, axis=2)


def f3_skill_mismatch(instance: WAPInstance, X: np.ndarray) -> float:
    """Per-assignment skill mismatch per Equation (4).

    f3(X) = Σ_{i ∈ W} Σ_{j ∈ T} x_ij ||max(0, d_j − s_i)||_1

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}

    Returns
    -------
    float
    """
    check_structure(instance, X)
    M = pair_skill_shortfall_matrix(instance)
    return float(np.sum(X.astype(np.float64) * M))


def f4_constraint_violation(
    instance: WAPInstance, X: np.ndarray, lam: float = 1.0
) -> float:
    """Raw constraint-violation penalty per Equation (5).

    f4 = U(X) + λ V(X)
    where:
      U(X) = Σ_j max(0, r_j − Σ_i x_ij)
      V(X) = Σ_i max(0, L_i(X) − c_i)

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}
    lam : float, default 1.0

    Returns
    -------
    float
    """
    check_structure(instance, X)
    U, V = f4_components(instance, X)
    return float(U + lam * V)


def evaluate(
    instance: WAPInstance, X: np.ndarray, lam: float = 1.0
) -> np.ndarray:
    """Evaluate all 4 objectives for a single solution.

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m)
    lam : float, default 1.0

    Returns
    -------
    np.ndarray, shape (4,), dtype float64
        [f1, f2, f3, f4]
    """
    check_structure(instance, X)
    X_flt = X.astype(np.float64)
    loads = X_flt @ instance.duration
    f1 = float(np.sum(loads * instance.cost))
    f2 = float(np.std(loads, ddof=0))

    M = pair_skill_shortfall_matrix(instance)
    f3 = float(np.sum(X_flt * M))

    U, V = f4_components(instance, X)
    f4 = float(U + lam * V)

    return np.array([f1, f2, f3, f4], dtype=np.float64)


def evaluate_batch(
    instance: WAPInstance, Xs: np.ndarray, lam: float = 1.0
) -> np.ndarray:
    """Vectorized evaluation of all 4 objectives for a population of solutions.

    Memory allocation is bounded by O(P · n · m) floats.

    Parameters
    ----------
    instance : WAPInstance
    Xs : np.ndarray, shape (pop_size, n, m)
    lam : float, default 1.0

    Returns
    -------
    np.ndarray, shape (pop_size, 4), dtype float64
        Each row is [f1, f2, f3, f4].
    """
    if Xs.ndim != 3 or Xs.shape[1:] != (instance.n, instance.m):
        raise StructuralViolationError(
            f"Xs batch shape {Xs.shape} incompatible with instance shape "
            f"(*, {instance.n}, {instance.m})"
        )

    Xs_flt = Xs.astype(np.float64)

    # 1. Loads: (pop_size, n) = Xs @ duration
    loads = np.einsum("pij,j->pi", Xs_flt, instance.duration)

    # f1: Total labour cost
    f1 = np.sum(loads * instance.cost[np.newaxis, :], axis=1)

    # f2: Workload imbalance (population std across workers, ddof=0)
    f2 = np.std(loads, axis=1, ddof=0)

    # f3: Per-assignment skill mismatch (Eq. 4)
    M = pair_skill_shortfall_matrix(instance)
    f3 = np.einsum("pij,ij->p", Xs_flt, M)

    # f4: Raw constraint violation (Eq. 5)
    workers_per_task = np.sum(Xs_flt, axis=1)  # (pop_size, m)
    U = np.sum(
        np.maximum(0.0, instance.staffing[np.newaxis, :] - workers_per_task),
        axis=1,
    )
    V = np.sum(
        np.maximum(0.0, loads - instance.capacity[np.newaxis, :]),
        axis=1,
    )
    f4 = U + lam * V

    return np.column_stack([f1, f2, f3, f4]).astype(np.float64)

