"""Objective functions f1–f4 for the Workforce Allocation Problem.

All functions follow the canonical mathematical model (MATHEMATICAL_MODEL.md §5).
- f1: Total labour cost (linear)
- f2: Workload imbalance (population standard deviation, ddof=0)
- f3: Skill mismatch (aggregate team skill-capacity shortfall) [D1 approved]
- f4: Constraint violation (dimensionless penalty U + λ V) [D2 approved]

Indicator space: (f1, f2, f3) on feasible solutions (f4 <= feas_tol).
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


def f3_skill_mismatch(instance: WAPInstance, X: np.ndarray) -> float:
    """Skill mismatch: aggregate team skill-capacity shortfall (approved D1).

    S_jk(X) = Σ_i s_ik · x_ij
    f3 = Σ_j Σ_k max(0, d_jk − S_jk(X))

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}

    Returns
    -------
    float
    """
    check_structure(instance, X)
    supply = X.astype(np.float64).T @ instance.skills  # (m, K)
    shortfall = np.maximum(0.0, instance.demand - supply)
    return float(np.sum(shortfall))


def f4_constraint_violation(
    instance: WAPInstance, X: np.ndarray, lam: float = 1.0
) -> float:
    """Dimensionless constraint-violation penalty (approved D2).

    f4 = U(X) + λ V(X)
    where:
      U(X) = Σ_j max(0, r_j − Σ_i x_ij) / r_j
      V(X) = Σ_i max(0, L_i(X) − c_i) / c_i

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
    loads = X.astype(np.float64) @ instance.duration
    f1 = float(np.sum(loads * instance.cost))
    f2 = float(np.std(loads, ddof=0))

    supply = X.astype(np.float64).T @ instance.skills
    f3 = float(np.sum(np.maximum(0.0, instance.demand - supply)))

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

    # Convert Xs to float64 for matrix multiplications
    Xs_flt = Xs.astype(np.float64)

    # 1. Loads: (pop_size, n) = Xs @ duration
    loads = np.einsum("pij,j->pi", Xs_flt, instance.duration)

    # f1: Total labour cost
    f1 = np.sum(loads * instance.cost[np.newaxis, :], axis=1)

    # f2: Workload imbalance (population std across workers, ddof=0)
    f2 = np.std(loads, axis=1, ddof=0)

    # 2. Supply: (pop_size, m, K) = Xs^T @ skills
    supply = np.einsum("pij,ik->pjk", Xs_flt, instance.skills)
    shortfall = np.maximum(0.0, instance.demand[np.newaxis, :, :] - supply)
    f3 = np.sum(shortfall, axis=(1, 2))

    # 3. f4: Dimensionless constraint violation
    # Under-staffing U(X)
    workers_per_task = np.sum(Xs_flt, axis=1)  # (pop_size, m)
    staff_shortfall = np.maximum(
        0.0, instance.staffing[np.newaxis, :] - workers_per_task
    ) / instance.staffing[np.newaxis, :]
    U = np.sum(staff_shortfall, axis=1)

    # Capacity overflow V(X)
    cap_overflow = np.maximum(
        0.0, loads - instance.capacity[np.newaxis, :]
    ) / instance.capacity[np.newaxis, :]
    V = np.sum(cap_overflow, axis=1)

    f4 = U + lam * V

    return np.column_stack([f1, f2, f3, f4]).astype(np.float64)

