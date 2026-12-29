"""Friedman test with tie correction and Iman-Davenport F-statistic.

See STATISTICAL_ANALYSIS.md §4 and §10.
"""

from __future__ import annotations

import numpy as np
import scipy.stats

from benchzero.errors import StatsError


def _compute_tie_sum(H: np.ndarray) -> float:
    """Compute the tie correction sum T = sum_i sum_g (t_g^3 - t_g).

    For each row i, groups of tied values are found and the sum
    (t_g^3 - t_g) is accumulated across all groups and all rows.
    """
    T = 0.0
    for i in range(H.shape[0]):
        row = np.round(H[i], 12)
        _, counts = np.unique(row, return_counts=True)
        for t_g in counts:
            T += t_g ** 3 - t_g
    return T


def friedman_test(
    ranks: np.ndarray,
    H: np.ndarray,
    alpha: float = 0.05,
    metric: str = "hv_rel",
) -> dict:
    """Perform the Friedman test with tie correction and Iman-Davenport F.

    Parameters
    ----------
    ranks : np.ndarray
        Rank matrix of shape (N, k), as returned by ``compute_ranks``.
    H : np.ndarray
        Original value matrix of shape (N, k), used only for tie correction.
    alpha : float, default 0.05
        Significance level.

    Returns
    -------
    dict
        Result dictionary with keys:
        - metric (str)
        - N, k (int)
        - chi2_raw, tie_correction, chi2, df (float)
        - p (float or str)
        - iman_davenport_F, iman_davenport_p (float or str)
        - alpha (float)
        - scipy_agreement (bool)
        - significant (bool)

    Raises
    ------
    StatsError
        If input dimensions are invalid.
    """
    if ranks.ndim != 2 or H.ndim != 2:
        raise StatsError("ranks and H must be 2-D arrays")
    N, k = ranks.shape
    if H.shape != (N, k):
        raise StatsError(f"H shape {H.shape} does not match ranks shape {ranks.shape}")
    if N < 2 or k < 2:
        raise StatsError(f"Requires N >= 2 and k >= 2, got N={N}, k={k}")
    if np.isnan(H).any() or np.isnan(ranks).any():
        raise StatsError(
            "Friedman test requires complete paired blocks without NaN values"
        )

    # Mean ranks R_j
    mean_ranks = np.mean(ranks, axis=0)

    # chi2_raw = [12N / (k(k+1))] * [sum_j R_j^2 - k(k+1)^2/4]
    chi2_raw = float(
        (12.0 * N / (k * (k + 1)))
        * (np.sum(mean_ranks ** 2) - k * (k + 1) ** 2 / 4.0)
    )

    # Tie correction
    T = _compute_tie_sum(H)
    C = 1.0 - T / (N * k * (k ** 2 - 1))

    if abs(C) < 1e-15:
        # All values tied in every row
        return {
            "metric": metric,
            "N": N,
            "k": k,
            "chi2_raw": chi2_raw,
            "tie_correction": float(C),
            "chi2": float("nan"),
            "df": k - 1,
            "p": "NaN",
            "iman_davenport_F": float("nan"),
            "iman_davenport_p": "NaN",
            "alpha": alpha,
            "scipy_agreement": True,
            "significant": False,
            "note": "all solvers tied",
        }

    chi2_F = chi2_raw / C
    df = k - 1
    p_val = float(scipy.stats.chi2.sf(chi2_F, df))

    # Cross-check with scipy.stats.friedmanchisquare
    # scipy applies tie correction internally and returns the corrected statistic
    columns = [H[:, j] for j in range(k)]
    scipy_stat, scipy_p = scipy.stats.friedmanchisquare(*columns)
    # Verify our tie-corrected chi2_F matches scipy's statistic and p-values agree
    scipy_ok = bool(
        abs(chi2_F - scipy_stat) < 1e-9 and abs(p_val - scipy_p) < 1e-9
    )

    # Iman-Davenport F-statistic
    denom = N * (k - 1) - chi2_F
    if denom <= 0:
        F_F = float("nan")
        p_F = float("nan")
    else:
        F_F = float((N - 1) * chi2_F / denom)
        df1 = k - 1
        df2 = (k - 1) * (N - 1)
        p_F = float(scipy.stats.f.sf(F_F, df1, df2))

    # Format p values per §4: scientific notation 3 sig digits, <1e-16 guard
    def _fmt_p(pv: float) -> str | float:
        if np.isnan(pv):
            return "NaN"
        if pv < 1e-16:
            return "< 1e-16"
        return pv

    return {
        "metric": metric,
        "N": N,
        "k": k,
        "chi2_raw": chi2_raw,
        "tie_correction": float(C),
        "chi2": chi2_F,
        "df": df,
        "p": _fmt_p(p_val),
        "iman_davenport_F": F_F,
        "iman_davenport_p": _fmt_p(p_F),
        "alpha": alpha,
        "scipy_agreement": bool(scipy_ok),
        "significant": bool(p_val < alpha),
    }
