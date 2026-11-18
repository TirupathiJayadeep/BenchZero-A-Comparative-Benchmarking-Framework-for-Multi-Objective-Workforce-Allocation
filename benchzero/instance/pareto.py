"""
Pareto dominance and non-dominated filtering utilities.

Used by every solver (to filter outputs) and every metric (to compute
reference fronts).  These must be correct — they are validated by
brute-force tests in Phase 8.
"""

from __future__ import annotations

import numpy as np


from benchzero.pareto.dominance import dominates as _dominates, non_dominated_mask as _non_dominated_mask

dominates = _dominates


def non_dominated_filter(F: np.ndarray) -> np.ndarray:
    """Return a boolean mask of the non-dominated rows in F.

    Delegates to the vectorized, lexicographic non_dominated_mask.
    """
    return _non_dominated_mask(F, unique=False)


def non_dominated_set(F: np.ndarray) -> np.ndarray:
    """Return the non-dominated subset of F.

    Parameters
    ----------
    F : np.ndarray, shape (N, n_obj)

    Returns
    -------
    np.ndarray, shape (M, n_obj), M ≤ N
        The non-dominated objective vectors.
    """
    mask = non_dominated_filter(F)
    return F[mask]


def non_dominated_union(*fronts: np.ndarray) -> np.ndarray:
    """Compute the non-dominated union of multiple fronts.

    Parameters
    ----------
    *fronts : np.ndarray
        Each shape (N_i, n_obj).

    Returns
    -------
    np.ndarray, shape (M, n_obj)
        The overall non-dominated set.
    """
    combined = np.vstack([f for f in fronts if len(f) > 0])
    return non_dominated_set(combined)


def crowding_distance(F: np.ndarray) -> np.ndarray:
    """Compute crowding distance for each point in the front.

    Parameters
    ----------
    F : np.ndarray, shape (N, n_obj)

    Returns
    -------
    np.ndarray, shape (N,)
        Crowding distance values (inf for boundary points).
    """
    N, n_obj = F.shape
    if N <= 2:
        return np.full(N, np.inf)

    dist = np.zeros(N)
    for k in range(n_obj):
        order = np.argsort(F[:, k])
        f_sorted = F[order, k]
        f_range = f_sorted[-1] - f_sorted[0]

        dist[order[0]] = np.inf
        dist[order[-1]] = np.inf

        if f_range > 0:
            for i in range(1, N - 1):
                dist[order[i]] += (f_sorted[i + 1] - f_sorted[i - 1]) / f_range

    return dist


def constraint_domination(f_a: np.ndarray, cv_a: float,
                          f_b: np.ndarray, cv_b: float) -> int:
    """Constraint-domination comparison (Deb et al., 2002).

    Returns
    -------
    int
        -1 if a is better, +1 if b is better, 0 if neither dominates.
    """
    # Both feasible: use Pareto dominance
    if cv_a == 0 and cv_b == 0:
        if dominates(f_a, f_b):
            return -1
        elif dominates(f_b, f_a):
            return 1
        return 0
    # One feasible, one not: feasible wins
    if cv_a == 0 and cv_b > 0:
        return -1
    if cv_b == 0 and cv_a > 0:
        return 1
    # Both infeasible: lower violation wins
    if cv_a < cv_b:
        return -1
    elif cv_b < cv_a:
        return 1
    return 0
