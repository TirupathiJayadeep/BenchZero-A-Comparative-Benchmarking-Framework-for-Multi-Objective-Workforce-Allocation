"""Ranking module with fractional tie-breaking and invariant validation.

See STATISTICAL_ANALYSIS.md §3 and §10.
"""

from __future__ import annotations

import numpy as np
import scipy.stats

from benchzero.errors import StatsError


def compute_ranks(
    H: np.ndarray,
    higher_is_better: bool = True,
    allow_nan: bool = True,
) -> np.ndarray:
    """Compute per-instance solver fractional ranks with strict invariant validation.

    Parameters
    ----------
    H : np.ndarray
        Matrix of metric values, shape (N, k).
    higher_is_better : bool, default True
        If True (e.g. HV), higher values receive rank 1.
        If False (e.g. IGD+, eps+), lower values receive rank 1.
        When ``allow_nan`` is True, NaN values are ranked worst (last).
    allow_nan : bool, default True
        If False, raises StatsError when any NaN is present (required for
        complete paired-block Friedman inference without missing-data imputation).

    Returns
    -------
    np.ndarray
        Matrix of ranks, shape (N, k).

    Raises
    ------
    StatsError
        If H is invalid or any ranking invariant is violated.
    """
    if H.ndim != 2:
        raise StatsError(f"Input matrix H must be 2-D, got shape {H.shape}")
    N, k = H.shape
    if N < 2 or k < 2:
        raise StatsError(f"Requires N >= 2 and k >= 2, got N={N}, k={k}")
    if not allow_nan and np.isnan(H).any():
        raise StatsError(
            "Missing (NaN) values are not permitted when allow_nan=False; "
            "use complete paired blocks rather than imputing worst ranks."
        )

    ranks = np.empty((N, k), dtype=np.float64)

    for i in range(N):
        row = H[i]
        nan_mask = np.isnan(row)
        n_nans = int(np.sum(nan_mask))

        if higher_is_better:
            # Round to 12 decimals to avoid float jitter (STATISTICAL_ANALYSIS §3)
            # Higher is better: negate so smallest is largest
            if np.any(nan_mask):
                # Valid entries ranked normally
                vals = np.round(row, 12)
                # Assign worst score to NaNs
                vals_clean = np.where(nan_mask, -np.inf, vals)
                r = scipy.stats.rankdata(-vals_clean, method="average")
                # Tie-average the NaNs at the end: rank range is (k - n_nans + 1) .. k
                avg_nan_rank = (k - n_nans + 1 + k) / 2.0
                r[nan_mask] = avg_nan_rank
            else:
                vals = np.round(row, 12)
                r = scipy.stats.rankdata(-vals, method="average")
        else:
            # Lower is better: rank 1 = smallest value
            if np.any(nan_mask):
                vals = np.round(row, 12)
                vals_clean = np.where(nan_mask, np.inf, vals)
                r = scipy.stats.rankdata(vals_clean, method="average")
                avg_nan_rank = (k - n_nans + 1 + k) / 2.0
                r[nan_mask] = avg_nan_rank
            else:
                vals = np.round(row, 12)
                r = scipy.stats.rankdata(vals, method="average")

        ranks[i] = r

    validate_rank_invariants(ranks)
    return ranks


def validate_rank_invariants(ranks: np.ndarray) -> None:
    """Validate mandatory mathematical ranking invariants (STATISTICAL_ANALYSIS §3).

    Invariants:
    1. Every row of ranks sums to k(k+1)/2.
    2. Sum of mean ranks over all solvers equals k(k+1)/2 (|error| <= 1e-9).
    3. For every solver, sum_i rank_ij is an integer multiple of 0.5 (|error| <= 1e-9).

    Raises
    ------
    StatsError
        If any invariant is violated.
    """
    N, k = ranks.shape
    expected_row_sum = k * (k + 1) / 2.0

    # Invariant 1: Every row sums to k(k+1)/2
    row_sums = np.sum(ranks, axis=1)
    if not np.allclose(row_sums, expected_row_sum, atol=1e-9):
        viol_idx = np.where(~np.isclose(row_sums, expected_row_sum, atol=1e-9))[0]
        raise StatsError(
            f"Invariant 1 violation: row {viol_idx[0]} sum is {row_sums[viol_idx[0]]}, "
            f"expected {expected_row_sum}"
        )

    # Invariant 2: Sum of mean ranks equals k(k+1)/2
    mean_ranks = np.mean(ranks, axis=0)
    sum_mean_ranks = float(np.sum(mean_ranks))
    if not np.isclose(sum_mean_ranks, expected_row_sum, atol=1e-9):
        raise StatsError(
            f"Invariant 2 violation: sum of mean ranks is {sum_mean_ranks}, "
            f"expected {expected_row_sum}"
        )

    # Invariant 3: For every solver, sum_i rank_ij is a multiple of 0.5
    col_sums = np.sum(ranks, axis=0)
    doubled = col_sums * 2.0
    if not np.allclose(doubled, np.round(doubled), atol=1e-9):
        viol_col = np.where(~np.isclose(doubled, np.round(doubled), atol=1e-9))[0]
        raise StatsError(
            f"Invariant 3 violation: column {viol_col[0]} rank sum {col_sums[viol_col[0]]} "
            f"is not an integer multiple of 0.5"
        )
