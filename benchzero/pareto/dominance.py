"""Pareto dominance operations.

Provides the dominance test, non-dominated filtering, set extraction,
union and deduplication.  These are dimension-agnostic (work for any
number of objectives) and do not depend on any pending decision.

Algorithm reference: PARETO_METRICS.md §9.
"""

from __future__ import annotations

import numpy as np

from benchzero.errors import BenchZeroError


def dominates(a: np.ndarray, b: np.ndarray) -> bool:
    """Return True if objective vector ``a`` Pareto-dominates ``b`` (all minimize).

    a ≺ b iff: a_k ≤ b_k for all k AND a_k < b_k for at least one k.
    No tolerance is used (MATHEMATICAL_MODEL.md §6).

    Parameters
    ----------
    a, b : np.ndarray, shape (d,)
        Objective vectors.
    """
    return bool(np.all(a <= b) and np.any(a < b))


def non_dominated_mask(F: np.ndarray, *, unique: bool = False) -> np.ndarray:
    """Return a boolean mask of the non-dominated rows in F.

    Uses lexicographic ordering for a single-pass algorithm:
    rows sorted lexicographically are processed in order; a row is
    discarded if any already-retained row dominates it.  Since no later
    row can dominate an earlier retained row in lexicographic order,
    one pass suffices.

    Parameters
    ----------
    F : np.ndarray, shape (N, d)
        Objective matrix (all minimized).
    unique : bool
        If True, among duplicate vectors (``np.allclose`` with
        rtol=1e-9, atol=1e-12), only the first (in input order) is kept.

    Returns
    -------
    np.ndarray, shape (N,), dtype bool
        True for non-dominated (and, if unique, non-duplicate) solutions.

    Raises
    ------
    ValueError
        If F is not 2-D or contains NaN/inf.
    """
    if F.ndim != 2:
        raise ValueError(f"F must be 2-D, got {F.ndim}-D array with shape {F.shape}")
    if not np.all(np.isfinite(F)):
        raise ValueError("F contains NaN or inf values")

    N, d = F.shape
    if N == 0:
        return np.empty(0, dtype=bool)

    # Sort lexicographically ascending: np.lexsort sorts by the last key
    # first, so we reverse the columns to get (col0, col1, ...) order.
    order = np.lexsort(F.T[::-1])

    mask = np.zeros(N, dtype=bool)

    # Pre-allocate array for retained rows' objectives
    kept_F = np.empty((N, d), dtype=F.dtype)
    n_kept = 0

    for p in order:
        f = F[p]

        if n_kept > 0:
            K = kept_F[:n_kept]

            # Check if any retained row dominates f
            le = K <= f                      # (n_kept, d)
            lt = K < f                       # (n_kept, d)
            dominated = np.any(np.all(le, axis=1) & np.any(lt, axis=1))
            if dominated:
                continue

            # Check for duplicates if requested
            if unique:
                is_dup = np.any(np.all(np.isclose(K, f, rtol=1e-9, atol=1e-12), axis=1))
                if is_dup:
                    continue

        kept_F[n_kept] = f
        n_kept += 1
        mask[p] = True

    return mask


def non_dominated_set(F: np.ndarray, *, unique: bool = False) -> np.ndarray:
    """Return the non-dominated subset of F.

    Parameters
    ----------
    F : np.ndarray, shape (N, d)
    unique : bool
        If True, deduplicate.

    Returns
    -------
    np.ndarray, shape (M, d), M ≤ N
        The non-dominated objective vectors.
    """
    mask = non_dominated_mask(F, unique=unique)
    return F[mask]


def union(*fronts: np.ndarray, unique: bool = True) -> np.ndarray:
    """Compute the non-dominated union of multiple fronts.

    Parameters
    ----------
    *fronts : np.ndarray
        Each shape (N_i, d).
    unique : bool
        If True (default), deduplicate the result.

    Returns
    -------
    np.ndarray, shape (M, d)
        The overall non-dominated set.
    """
    non_empty = [f for f in fronts if len(f) > 0]
    if len(non_empty) == 0:
        if len(fronts) > 0:
            return np.empty((0, fronts[0].shape[1]))
        return np.empty((0, 0))
    combined = np.vstack(non_empty)
    return non_dominated_set(combined, unique=unique)


def dedupe(F: np.ndarray, *, rtol: float = 1e-9, atol: float = 1e-12) -> np.ndarray:
    """Remove duplicate rows from F, keeping the first occurrence.

    Two rows are considered duplicates if ``np.allclose(a, b, rtol, atol)``.

    Parameters
    ----------
    F : np.ndarray, shape (N, d)
    rtol, atol : float
        Tolerance parameters for ``np.allclose``.

    Returns
    -------
    np.ndarray, shape (M, d), M ≤ N
        Deduplicated array preserving input order.
    """
    if len(F) == 0:
        return F.copy()

    keep = [0]
    for i in range(1, len(F)):
        is_dup = False
        for j in keep:
            if np.allclose(F[i], F[j], rtol=rtol, atol=atol):
                is_dup = True
                break
        if not is_dup:
            keep.append(i)

    return F[keep]

