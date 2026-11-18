"""
Objective functions f1–f4 for the Workforce Allocation Problem.

All functions follow Eq. 2–5 from the paper exactly.
Both single-solution and batch (population) versions are provided.

Indicator space: (f1, f2, f3) on feasible solutions (f4 = 0).
f4 is a feasibility gate, not an optimization objective in the indicator suite.
"""

from __future__ import annotations

import numpy as np

from benchzero.instance.instance import WAPInstance
from benchzero.config import LAMBDA_PENALTY


# ═══════════════════════════════════════════════════════════════════════════════
# Single-solution objective functions
# ═══════════════════════════════════════════════════════════════════════════════

def f1_total_cost(instance: WAPInstance, X: np.ndarray) -> float:
    """Total labour cost: Σ_i Σ_j ρ_i · h_j · x_ij.

    Parameters
    ----------
    instance : WAPInstance
    X : np.ndarray, shape (n, m), values in {0, 1}
    """
    # cost (n,) * duration (m,) via outer product, elementwise with X
    return float(np.sum(X * np.outer(instance.cost, instance.duration)))


def f2_workload_imbalance(instance: WAPInstance, X: np.ndarray) -> float:
    """Workload imbalance: std deviation of per-worker total work-hours.

    Per-worker load: L_i = Σ_j h_j · x_ij.
    f2 = std(L).
    """
    loads = X @ instance.duration  # (n,)
    return float(np.std(loads))


def f3_skill_mismatch(instance: WAPInstance, X: np.ndarray) -> float:
    """Skill mismatch: per-task shortfall summed over tasks and skills.

    For each task j, the aggregate skill supply is Σ_i s_ik · x_ij.
    Shortfall = max(0, d_jk − supply_jk).
    f3 = Σ_j Σ_k shortfall_jk.
    """
    # supply: (m, K) = X^T @ skills
    supply = X.T @ instance.skills  # (m, K)
    shortfall = np.maximum(0.0, instance.demand - supply)  # (m, K)
    return float(np.sum(shortfall))


def f4_constraint_violation(instance: WAPInstance, X: np.ndarray) -> float:
    """Constraint-violation penalty (feasibility gate).

    Two components:
      1. Capacity overflow:  Σ_i max(0, Σ_j h_j·x_ij − c_i)
      2. Staffing shortfall: Σ_j max(0, r_j − Σ_i x_ij)

    f4 = capacity_overflow + λ · staffing_shortfall

    Availability is assumed to be enforced during decoding (mask), so it
    is not penalized here — but we assert it.
    """
    # Capacity overflow
    loads = X @ instance.duration  # (n,)
    cap_overflow = np.sum(np.maximum(0.0, loads - instance.capacity))

    # Staffing shortfall
    workers_per_task = np.sum(X, axis=0)  # (m,)
    staff_shortfall = np.sum(np.maximum(0.0, instance.staffing - workers_per_task))

    return float(cap_overflow + LAMBDA_PENALTY * staff_shortfall)


def evaluate(instance: WAPInstance, X: np.ndarray) -> np.ndarray:
    """Evaluate all 4 objectives for a single solution.

    Returns
    -------
    np.ndarray, shape (4,)
        [f1, f2, f3, f4]
    """
    return np.array([
        f1_total_cost(instance, X),
        f2_workload_imbalance(instance, X),
        f3_skill_mismatch(instance, X),
        f4_constraint_violation(instance, X),
    ])


def is_feasible(instance: WAPInstance, X: np.ndarray) -> bool:
    """Check if a solution is feasible (f4 = 0 and availability respected)."""
    # Availability check
    if np.any(X[~instance.availability] > 0):
        return False
    return f4_constraint_violation(instance, X) == 0.0


def feasibility_report(instance: WAPInstance, X: np.ndarray) -> dict:
    """Detailed feasibility breakdown for debugging."""
    loads = X @ instance.duration
    workers_per_task = np.sum(X, axis=0)

    cap_violations = np.maximum(0.0, loads - instance.capacity)
    staff_violations = np.maximum(0.0, instance.staffing - workers_per_task)
    avail_violations = np.sum(X[~instance.availability] > 0)

    return {
        "is_feasible": is_feasible(instance, X),
        "f4": f4_constraint_violation(instance, X),
        "n_capacity_violations": int(np.sum(cap_violations > 0)),
        "total_capacity_overflow": float(np.sum(cap_violations)),
        "n_staffing_violations": int(np.sum(staff_violations > 0)),
        "total_staffing_shortfall": float(np.sum(staff_violations)),
        "n_availability_violations": int(avail_violations),
        "max_worker_load": float(np.max(loads)),
        "min_worker_capacity": float(np.min(instance.capacity)),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Batch (population) evaluation — vectorized
# ═══════════════════════════════════════════════════════════════════════════════

def evaluate_batch(instance: WAPInstance, Xs: np.ndarray) -> np.ndarray:
    """Evaluate all 4 objectives for a population of solutions.

    Parameters
    ----------
    instance : WAPInstance
    Xs : np.ndarray, shape (pop_size, n, m), values in {0, 1}

    Returns
    -------
    np.ndarray, shape (pop_size, 4)
        Each row is [f1, f2, f3, f4].
    """
    pop_size = Xs.shape[0]
    n, m, K = instance.n, instance.m, instance.K

    # ── f1: Total cost ────────────────────────────────────────────────────
    # cost_matrix (n, m) = outer(cost, duration)
    cost_matrix = np.outer(instance.cost, instance.duration)  # (n, m)
    f1 = np.sum(Xs * cost_matrix[np.newaxis, :, :], axis=(1, 2))  # (pop,)

    # ── f2: Workload imbalance ────────────────────────────────────────────
    # loads (pop, n) = Xs @ duration
    loads = np.einsum("pij,j->pi", Xs, instance.duration)  # (pop, n)
    f2 = np.std(loads, axis=1)  # (pop,)

    # ── f3: Skill mismatch ────────────────────────────────────────────────
    # supply (pop, m, K) = Xs^T @ skills = einsum("pij,ik->pjk", Xs, skills)
    supply = np.einsum("pij,ik->pjk", Xs, instance.skills)  # (pop, m, K)
    shortfall = np.maximum(0.0, instance.demand[np.newaxis, :, :] - supply)
    f3 = np.sum(shortfall, axis=(1, 2))  # (pop,)

    # ── f4: Constraint violation ──────────────────────────────────────────
    cap_overflow = np.sum(np.maximum(0.0, loads - instance.capacity[np.newaxis, :]), axis=1)
    workers_per_task = np.sum(Xs, axis=1)  # (pop, m)
    staff_shortfall = np.sum(
        np.maximum(0.0, instance.staffing[np.newaxis, :] - workers_per_task), axis=1
    )
    f4 = cap_overflow + LAMBDA_PENALTY * staff_shortfall  # (pop,)

    return np.column_stack([f1, f2, f3, f4])  # (pop, 4)
