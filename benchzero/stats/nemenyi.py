"""Nemenyi post-hoc test with pairwise p-values and CD groups.

See STATISTICAL_ANALYSIS.md §5 and §10.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import scipy.stats

from benchzero.errors import StatsError


def _compute_cd_groups(
    solver_keys: list[str],
    mean_ranks: np.ndarray,
    CD: float,
) -> list[list[str]]:
    """Compute maximal groups of solvers whose rank span <= CD.

    Solvers are sorted by mean rank. Groups are maximal sets of
    consecutive (by rank order) solvers whose highest - lowest rank <= CD.

    Returns
    -------
    list[list[str]]
        Each inner list contains solver keys belonging to one group.
    """
    # Sort solvers by mean rank
    order = np.argsort(mean_ranks)
    sorted_keys = [solver_keys[i] for i in order]
    sorted_ranks = mean_ranks[order]

    groups: list[list[str]] = []
    k = len(sorted_keys)

    for i in range(k):
        group = [sorted_keys[i]]
        for j in range(i + 1, k):
            if sorted_ranks[j] - sorted_ranks[i] <= CD:
                group.append(sorted_keys[j])
            else:
                break
        # Only add maximal groups (length > 1)
        if len(group) > 1:
            # Check if this group is a subset of an already-found group
            is_subset = False
            for existing in groups:
                if set(group).issubset(set(existing)):
                    is_subset = True
                    break
            if not is_subset:
                groups.append(group)

    return groups


def nemenyi_test(
    ranks: np.ndarray,
    solver_keys: list[str],
    alpha: float = 0.05,
    friedman_significant: bool = True,
) -> dict:
    """Perform the Nemenyi post-hoc test.

    Parameters
    ----------
    ranks : np.ndarray
        Rank matrix of shape (N, k).
    solver_keys : list[str]
        Solver names in column order.
    alpha : float, default 0.05
        Family-wise significance level.
    friedman_significant : bool, default True
        Whether the Friedman test rejected H0. If False, no post-hoc
        conclusions are drawn (STATISTICAL_ANALYSIS §5).

    Returns
    -------
    dict
        Result dictionary with keys:
        - alpha, q_range, q_alpha, SE, CD (float)
        - groups (list of lists)
        - post_hoc_interpretable (bool)
        - pairwise (list of dicts)

    Raises
    ------
    StatsError
        If input dimensions are invalid.
    """
    if ranks.ndim != 2:
        raise StatsError(f"ranks must be 2-D, got shape {ranks.shape}")
    N, k = ranks.shape
    if N < 2 or k < 2:
        raise StatsError(f"Requires N >= 2 and k >= 2, got N={N}, k={k}")
    if len(solver_keys) != k:
        raise StatsError(
            f"solver_keys length {len(solver_keys)} != k={k}"
        )

    # SE = sqrt(k(k+1) / (6N))
    SE = float(np.sqrt(k * (k + 1) / (6 * N)))

    # q_range from studentized range distribution
    # ppf(1-alpha, k, df=inf)
    q_range = float(scipy.stats.studentized_range.ppf(1 - alpha, k, np.inf))

    # Demscar's critical value: q_alpha = q_range / sqrt(2)
    q_alpha = q_range / np.sqrt(2)

    # Critical difference
    CD = float(q_alpha * SE)

    # Mean ranks
    mean_ranks = np.mean(ranks, axis=0)

    # Pairwise comparisons
    pairwise: list[dict] = []
    for i, j in combinations(range(k), 2):
        abs_diff = float(abs(mean_ranks[i] - mean_ranks[j]))
        # p_ab = studentized_range.sf(sqrt(2) * |Delta_R| / SE, k, inf)
        z_val = np.sqrt(2) * abs_diff / SE
        p_val = float(scipy.stats.studentized_range.sf(z_val, k, np.inf))
        significant = bool(friedman_significant and abs_diff > CD)
        pairwise.append({
            "solver_a": solver_keys[i],
            "solver_b": solver_keys[j],
            "abs_rank_diff": round(abs_diff, 6),
            "p": p_val,
            "significant": significant,
        })

    # CD groups
    groups = _compute_cd_groups(solver_keys, mean_ranks, CD) if friedman_significant else []

    return {
        "alpha": alpha,
        "q_range": q_range,
        "q_alpha": float(q_alpha),
        "SE": SE,
        "CD": CD,
        "groups": groups,
        "post_hoc_interpretable": friedman_significant,
        "pairwise": pairwise,
        "mean_ranks": {solver_keys[j]: float(mean_ranks[j]) for j in range(k)},
    }


def critical_value_q_alpha(k: int, alpha: float = 0.05) -> float:
    """Return the Nemenyi critical value q_alpha for k treatments.

    Parameters
    ----------
    k : int
        Number of treatments (solvers).
    alpha : float, default 0.05
        Significance level.

    Returns
    -------
    float
        q_alpha = ppf(1-alpha, k, inf) / sqrt(2).
    """
    q_range = float(scipy.stats.studentized_range.ppf(1 - alpha, k, np.inf))
    return float(q_range / np.sqrt(2))
