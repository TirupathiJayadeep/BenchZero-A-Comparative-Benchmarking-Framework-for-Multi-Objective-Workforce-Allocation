"""Full statistical analysis pipeline.

See STATISTICAL_ANALYSIS.md §6-§8.
Produces all output files in results/<run>/stats/.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

import numpy as np
import pandas as pd

from benchzero.errors import StatsError
from benchzero.metrics.compute import RunSummary, compute_metrics_table, aggregate_by_instance_solver
from benchzero.solvers.registry import SOLVER_KEYS
from benchzero.stats.friedman import friedman_test
from benchzero.stats.nemenyi import nemenyi_test
from benchzero.stats.ranking import compute_ranks

if TYPE_CHECKING:
    from benchzero.config import ExperimentConfig
    from benchzero.instance.instance import WAPInstance


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pivot_metric(
    agg_df: pd.DataFrame,
    metric: str,
    instance_order: list[str],
    solver_order: list[str],
) -> np.ndarray:
    """Pivot aggregated metrics into an (N, k) matrix.

    Parameters
    ----------
    agg_df : pd.DataFrame
        Output of ``aggregate_by_instance_solver``.
    metric : str
        Column name to pivot (e.g. ``'hv_rel'``).
    instance_order : list[str]
        Instance IDs defining row order.
    solver_order : list[str]
        Solver keys defining column order.

    Returns
    -------
    np.ndarray
        Shape (N, k).
    """
    pivot = agg_df.pivot_table(
        index="instance_id",
        columns="solver",
        values=metric,
        aggfunc="first",
    )
    # Reindex to canonical order, filling missing with NaN
    pivot = pivot.reindex(index=instance_order, columns=solver_order)
    return pivot.to_numpy(dtype=np.float64)


def _validate_H(H: np.ndarray, N: int, k: int) -> None:
    """Validate the input matrix H per STATISTICAL_ANALYSIS §2."""
    if H.shape != (N, k):
        raise StatsError(f"Expected H shape ({N}, {k}), got {H.shape}")
    if N < 2:
        raise StatsError(f"N must be >= 2, got {N}")
    if k < 2:
        raise StatsError(f"k must be >= 2, got {k}")


def _fmt_p(pv) -> str:
    """Format p-value: scientific notation with 3 sig digits."""
    if isinstance(pv, str):
        return pv
    if np.isnan(pv):
        return "NaN"
    if pv < 1e-16:
        return "< 1e-16"
    return f"{pv:.3e}"


# ---------------------------------------------------------------------------
# Supplementary tests for IGD+ and eps+ (§7)
# ---------------------------------------------------------------------------

def _run_supplementary_test(
    agg_df: pd.DataFrame,
    metric: str,
    instance_order: list[str],
    solver_order: list[str],
    alpha: float,
) -> dict:
    """Run Friedman + Nemenyi for a supplementary indicator on a complete paired block.

    Missing (NaN) observations (e.g. NOT_RUN exact cells on large instances or
    zero-solution runs where distance indicators are undefined) are never imputed
    or ranked last; instead, the largest complete paired block is tested.
    """
    H_full = _pivot_metric(agg_df, metric, instance_order, solver_order)

    # First restrict to instances where NOT_RUN is absent (or minimal row missingness):
    # drop rows where any solver is marked not_run in agg_df
    not_run_pairs = set(
        zip(
            agg_df.loc[agg_df["not_run"].astype(bool), "instance_id"],
            agg_df.loc[agg_df["not_run"].astype(bool), "solver"],
        )
    )
    not_run_insts = {iid for (iid, s) in not_run_pairs if s in solver_order}
    kept_inst_idx = [i for i, iid in enumerate(instance_order) if iid not in not_run_insts]
    if not kept_inst_idx:
        kept_inst_idx = list(range(len(instance_order)))

    H_inst = H_full[kept_inst_idx]
    kept_insts = [instance_order[i] for i in kept_inst_idx]

    # Candidate A: keep all solvers, drop any remaining rows with NaN
    row_ok = ~np.isnan(H_inst).any(axis=1)
    n_cells_a = int(np.sum(row_ok)) * len(solver_order)

    # Candidate B: drop solvers with NaN in H_inst, keep all kept_insts
    col_ok = ~np.isnan(H_inst).any(axis=0)
    n_cells_b = len(kept_insts) * int(np.sum(col_ok))

    if n_cells_b >= n_cells_a and int(np.sum(col_ok)) >= 2 and len(kept_insts) >= 2:
        eval_solvers = [s for j, s in enumerate(solver_order) if col_ok[j]]
        eval_insts = kept_insts
        H_clean = H_inst[:, col_ok]
    elif int(np.sum(row_ok)) >= 2 and len(solver_order) >= 2:
        eval_solvers = list(solver_order)
        eval_insts = [iid for i, iid in enumerate(kept_insts) if row_ok[i]]
        H_clean = H_inst[row_ok]
    else:
        return {
            "metric": metric,
            "N": 0,
            "k": 0,
            "evaluated_instances": [],
            "evaluated_solvers": [],
            "excluded_instances": list(instance_order),
            "excluded_solvers": list(solver_order),
            "friedman": {"metric": metric, "significant": False, "note": "insufficient complete observations"},
            "nemenyi": {"post_hoc_interpretable": False},
        }

    ranks = compute_ranks(H_clean, higher_is_better=False, allow_nan=False)
    fr = friedman_test(ranks, H_clean, alpha=alpha, metric=metric)
    nem = nemenyi_test(
        ranks,
        eval_solvers,
        alpha=alpha,
        friedman_significant=fr["significant"],
    )
    return {
        "metric": metric,
        "N": fr["N"],
        "k": fr["k"],
        "evaluated_instances": eval_insts,
        "evaluated_solvers": eval_solvers,
        "excluded_instances": [iid for iid in instance_order if iid not in eval_insts],
        "excluded_solvers": [s for s in solver_order if s not in eval_solvers],
        "friedman": fr,
        "nemenyi": nem,
    }


# ---------------------------------------------------------------------------
# Improvement NSGA-III vs NSGA-II (§8)
# ---------------------------------------------------------------------------

def _compute_improvement(agg_df: pd.DataFrame, instance_order: list[str]) -> dict:
    """Compute per-instance HV improvement of NSGA-III over NSGA-II.

    Formula: improvement_i = 100 * (h3 - h2) / h2.
    If h2 = 0: null (excluded from mean).
    """
    per_instance: list[float | None] = []
    per_regime: dict[str, list[float]] = {"small": [], "medium": [], "large": []}
    n_better = 0

    for inst_id in instance_order:
        row_n2 = agg_df[(agg_df["instance_id"] == inst_id) & (agg_df["solver"] == "nsga2")]
        row_n3 = agg_df[(agg_df["instance_id"] == inst_id) & (agg_df["solver"] == "nsga3")]

        if row_n2.empty or row_n3.empty:
            per_instance.append(None)
            continue

        h2 = float(row_n2["hv_rel"].iloc[0])
        h3 = float(row_n3["hv_rel"].iloc[0])

        if h2 == 0.0:
            per_instance.append(None)
            continue

        imp = 100.0 * (h3 - h2) / h2
        per_instance.append(round(imp, 6))
        if h3 > h2:
            n_better += 1

        regime = str(row_n2["regime"].iloc[0])
        if regime in per_regime:
            per_regime[regime].append(imp)

    valid = [v for v in per_instance if v is not None]
    per_regime_mean = {
        r: round(float(np.mean(vals)), 6) if vals else None
        for r, vals in per_regime.items()
    }

    return {
        "per_instance_percent": per_instance,
        "mean_percent": round(float(np.mean(valid)), 6) if valid else None,
        "median_percent": round(float(np.median(valid)), 6) if valid else None,
        "per_regime_mean_percent": per_regime_mean,
        "n_instances_nsga3_better": n_better,
        "n_instances_valid": len(valid),
    }


# ---------------------------------------------------------------------------
# Runtime variability (§8)
# ---------------------------------------------------------------------------

def _compute_runtime_variability(
    metrics_df: pd.DataFrame,
    solver_order: list[str],
) -> pd.DataFrame:
    """Per regime x solver: mean (over instances) of across-seed std of CPU and wall runtimes.

    Only stochastic solvers (family != 'exact' and family != 'heuristic')
    have meaningful std across seeds.
    """
    rows: list[dict] = []
    stochastic_solvers = [s for s in solver_order if s not in ("milp_eps", "cp_lex", "greedy_cost", "list_balance")]

    for regime in ["small", "medium", "large"]:
        regime_df = metrics_df[metrics_df["regime"] == regime]
        for solver in solver_order:
            solver_df = regime_df[regime_df["solver"] == solver]
            if solver_df.empty:
                continue

            per_inst_wall_std = []
            per_inst_cpu_std = []
            for _inst_id, grp in solver_df.groupby("instance_id"):
                valid_w = grp[~grp["not_run"]]["runtime_wall_s"].dropna()
                if len(valid_w) > 1:
                    per_inst_wall_std.append(float(np.std(valid_w, ddof=1)))
                elif len(valid_w) == 1:
                    per_inst_wall_std.append(0.0)

                valid_c = grp[~grp["not_run"]]["runtime_cpu_s"].dropna()
                if len(valid_c) > 1:
                    per_inst_cpu_std.append(float(np.std(valid_c, ddof=1)))
                elif len(valid_c) == 1:
                    per_inst_cpu_std.append(0.0)

            mean_wall_std = float(np.mean(per_inst_wall_std)) if per_inst_wall_std else float("nan")
            mean_cpu_std = float(np.mean(per_inst_cpu_std)) if per_inst_cpu_std else float("nan")
            rows.append({
                "regime": regime,
                "solver": solver,
                "mean_runtime_cpu_std_s": round(mean_cpu_std, 4),
                "mean_runtime_std_s": round(mean_wall_std, 4),
                "is_stochastic": solver in stochastic_solvers,
            })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Descriptive by regime (S3)
# ---------------------------------------------------------------------------

def _compute_descriptive_by_regime(
    agg_df: pd.DataFrame,
    metrics_df: pd.DataFrame,
    solver_order: list[str],
) -> pd.DataFrame:
    """Per regime x solver descriptive statistics (sensitivity S3).

    Computes summaries strictly over executed runs (NOT_RUN omitted as NaN).
    Includes both CPU and wall-clock runtimes plus execution counts.
    """
    rows: list[dict] = []
    exact_solvers = {"milp_eps", "cp_lex"}

    for regime in ["small", "medium", "large"]:
        regime_agg = agg_df[agg_df["regime"] == regime]
        regime_raw = metrics_df[metrics_df["regime"] == regime]

        for solver in solver_order:
            s_agg = regime_agg[regime_agg["solver"] == solver]
            s_raw = regime_raw[regime_raw["solver"] == solver]

            if s_agg.empty:
                continue

            hv_vals = s_agg["hv_rel"].dropna().to_numpy(dtype=np.float64)
            rt_wall = s_raw[~s_raw["not_run"]]["runtime_wall_s"].dropna().to_numpy(dtype=np.float64)
            rt_cpu = s_raw[~s_raw["not_run"]]["runtime_cpu_s"].dropna().to_numpy(dtype=np.float64)
            feas_vals = s_agg["feasibility_rate"].dropna().to_numpy(dtype=np.float64)
            n_not_run_inst = int(s_agg["not_run"].astype(bool).sum())
            n_exec_inst = int(len(s_agg) - n_not_run_inst)

            row = {
                "regime": regime,
                "solver": solver,
                "n_instances_executed": n_exec_inst,
                "n_instances_not_run": n_not_run_inst,
                "hv_rel_mean": round(float(np.mean(hv_vals)), 6) if len(hv_vals) > 0 else float("nan"),
                "hv_rel_median": round(float(np.median(hv_vals)), 6) if len(hv_vals) > 0 else float("nan"),
                "hv_rel_std": round(float(np.std(hv_vals, ddof=0)), 6) if len(hv_vals) > 0 else float("nan"),
                "hv_rel_min": round(float(np.min(hv_vals)), 6) if len(hv_vals) > 0 else float("nan"),
                "hv_rel_max": round(float(np.max(hv_vals)), 6) if len(hv_vals) > 0 else float("nan"),
                "runtime_cpu_mean": round(float(np.mean(rt_cpu)), 4) if len(rt_cpu) > 0 else float("nan"),
                "runtime_cpu_median": round(float(np.median(rt_cpu)), 4) if len(rt_cpu) > 0 else float("nan"),
                "runtime_cpu_std": round(float(np.std(rt_cpu, ddof=0)), 4) if len(rt_cpu) > 0 else float("nan"),
                "runtime_wall_mean": round(float(np.mean(rt_wall)), 4) if len(rt_wall) > 0 else float("nan"),
                "runtime_wall_median": round(float(np.median(rt_wall)), 4) if len(rt_wall) > 0 else float("nan"),
                "runtime_wall_std": round(float(np.std(rt_wall, ddof=0)), 4) if len(rt_wall) > 0 else float("nan"),
                "runtime_wall_min": round(float(np.min(rt_wall)), 4) if len(rt_wall) > 0 else float("nan"),
                "runtime_wall_max": round(float(np.max(rt_wall)), 4) if len(rt_wall) > 0 else float("nan"),
                "feasibility_rate_mean": round(float(np.mean(feas_vals)), 6) if len(feas_vals) > 0 else float("nan"),
                "n_instances": len(hv_vals),
            }

            # For exact solvers, count by status
            if solver in exact_solvers:
                status_counts = s_raw["status"].value_counts().to_dict()
                row["status_counts"] = status_counts

            rows.append(row)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Sensitivity S1: complete-case (N=10, k=8)
# ---------------------------------------------------------------------------

def _run_sensitivity_s1(
    agg_df: pd.DataFrame,
    solver_order: list[str],
    alpha: float,
) -> dict:
    """S1: Only instances (S1-S5, M1-M5) where all active solvers executed without missing values."""
    s1_instances = sorted(
        agg_df[agg_df["regime"].isin(["small", "medium"])]["instance_id"].unique()
    )
    H = _pivot_metric(agg_df, "hv_rel", s1_instances, solver_order)
    valid_mask = ~np.isnan(H).any(axis=1)
    s1_instances = [iid for i, iid in enumerate(s1_instances) if valid_mask[i]]
    H = H[valid_mask]
    N, k = H.shape

    if N < 2 or k < 2:
        return {"label": "S1_complete_case", "N": N, "k": k, "note": "insufficient complete instances"}

    ranks = compute_ranks(H, higher_is_better=True, allow_nan=False)
    fr = friedman_test(ranks, H, alpha=alpha, metric="hv_rel")
    nem = nemenyi_test(
        ranks, solver_order, alpha=alpha,
        friedman_significant=fr["significant"],
    )

    return {
        "label": "S1_complete_case",
        "N": N,
        "k": k,
        "instances": s1_instances,
        "approximate": N <= 10,
        "friedman": fr,
        "nemenyi": nem,
    }


# ---------------------------------------------------------------------------
# Sensitivity S2: without exact solvers (N=15, k=6, recompute reference)
# ---------------------------------------------------------------------------

def _run_sensitivity_s2(
    summaries: Sequence[RunSummary],
    cfg: "ExperimentConfig",
    instance_order: list[str],
    alpha: float,
    solver_order: list[str] | None = None,
) -> dict:
    """S2: Non-exact solvers across all instances with recomputed reference fronts."""
    base_solvers = solver_order if solver_order is not None else list(SOLVER_KEYS)
    non_exact = [s for s in base_solvers if s not in ("milp_eps", "cp_lex")]
    if len(non_exact) < 2:
        return {"label": "S2_without_exact", "N": 0, "k": len(non_exact), "note": "fewer than 2 non-exact solvers"}

    # Recompute metrics with solver_subset
    metrics_df = compute_metrics_table(summaries, cfg, solver_subset=non_exact)
    agg_df = aggregate_by_instance_solver(metrics_df)

    H = _pivot_metric(agg_df, "hv_rel", instance_order, non_exact)
    valid_mask = ~np.isnan(H).any(axis=1)
    kept_inst = [iid for i, iid in enumerate(instance_order) if valid_mask[i]]
    H = H[valid_mask]
    N, k = H.shape

    if N < 2 or k < 2:
        return {"label": "S2_without_exact", "N": N, "k": k, "note": "insufficient complete instances"}

    ranks = compute_ranks(H, higher_is_better=True, allow_nan=False)
    fr = friedman_test(ranks, H, alpha=alpha, metric="hv_rel")
    nem = nemenyi_test(
        ranks, non_exact, alpha=alpha,
        friedman_significant=fr["significant"],
    )

    return {
        "label": "S2_without_exact",
        "N": N,
        "k": k,
        "instances": kept_inst,
        "solver_subset": non_exact,
        "friedman": fr,
        "nemenyi": nem,
        "metrics_subset_path": "metrics_subset_no_exact.csv",
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_statistical_analysis(
    run_dir: Path,
    cfg: "ExperimentConfig",
    instances: Sequence["WAPInstance"],
    summaries: Sequence[RunSummary] | None = None,
    agg_df: pd.DataFrame | None = None,
    metrics_df: pd.DataFrame | None = None,
    is_smoke: bool = False,
) -> dict:
    """Execute the full statistical analysis and write output files.

    Parameters
    ----------
    run_dir : Path
        Root output directory (e.g. ``results/official_run``).
    cfg : ExperimentConfig
    instances : Sequence[WAPInstance]
        All 15 instances.
    summaries : Sequence[RunSummary] | None
        Run summaries. If None, loaded from ``run_dir``.
    agg_df : pd.DataFrame | None
        Aggregated metrics. If None, computed from summaries.
    metrics_df : pd.DataFrame | None
        Raw metrics. If None, computed from summaries.
    is_smoke : bool
        If True, stamp "SMOKE RUN" and skip paper_tables.

    Returns
    -------
    dict
        Summary dictionary (written to stats_summary.json).
    """
    from benchzero.benchmark.storage import load_summaries as _load_summaries

    alpha = cfg.friedman_alpha
    instance_order = [inst.id for inst in instances]

    # Load data if not provided
    if summaries is None:
        summaries = _load_summaries(run_dir, instances)
    if metrics_df is None:
        metrics_df = compute_metrics_table(summaries, cfg)
    if agg_df is None:
        agg_df = aggregate_by_instance_solver(metrics_df)

    present_solvers = set(agg_df["solver"].unique())
    solver_order = [s for s in SOLVER_KEYS if s in present_solvers]
    if not solver_order:
        solver_order = list(SOLVER_KEYS)

    run_inst_ids = set(agg_df["instance_id"].unique())
    instance_order = [inst.id for inst in instances if inst.id in run_inst_ids]
    if not instance_order:
        instance_order = [inst.id for inst in instances]

    stats_dir = run_dir / "stats"
    stats_dir.mkdir(parents=True, exist_ok=True)

    # --- Main analysis: HV ranking strictly on complete paired blocks ---
    H_raw = _pivot_metric(agg_df, "hv_rel", instance_order, solver_order)
    n_not_run_cells = int(agg_df["not_run"].astype(bool).sum()) if "not_run" in agg_df.columns else 0
    n_missing_cells = int(np.sum(np.isnan(H_raw)))

    complete_row_mask = ~np.isnan(H_raw).any(axis=1)
    complete_instances = [iid for i, iid in enumerate(instance_order) if complete_row_mask[i]]
    excluded_instances = [iid for i, iid in enumerate(instance_order) if not complete_row_mask[i]]

    if n_missing_cells > 0:
        H = H_raw[complete_row_mask]
        eval_instances = complete_instances
        analysis_design = "complete_case_all_solvers"
        missing_note = (
            f"{n_not_run_cells} NOT_RUN cells ({len(excluded_instances)} instances: {excluded_instances}) "
            f"were excluded as NaN rather than treated as 0.0 or ranked last. "
            f"Main 8-solver Friedman/Nemenyi uses complete paired cases (N={len(eval_instances)}, k={len(solver_order)}); "
            f"full N={len(instance_order)} inference across scalable solvers is provided in S2."
        )
    else:
        H = H_raw
        eval_instances = instance_order
        analysis_design = "full_complete"
        missing_note = "Complete paired matrix across all instances and executed solvers (0 missing observations)."

    N, k = H.shape
    _validate_H(H, N, k)

    ranks = compute_ranks(H, higher_is_better=True, allow_nan=False)
    mean_ranks = np.mean(ranks, axis=0)

    # Write rank_matrix.csv
    rank_df = pd.DataFrame(
        ranks,
        index=eval_instances,
        columns=solver_order,
    )
    rank_df.index.name = "instance_id"
    rank_df.to_csv(stats_dir / "rank_matrix.csv")

    # Write mean_ranks.csv
    mr_df = pd.DataFrame({
        "solver": solver_order,
        "mean_rank": [float(mean_ranks[j]) for j in range(k)],
    })
    mr_df["order"] = mr_df["mean_rank"].rank(method="min").astype(int)
    mr_df = mr_df.sort_values("mean_rank")
    mr_df.to_csv(stats_dir / "mean_ranks.csv", index=False)

    # Friedman test
    fr = friedman_test(ranks, H, alpha=alpha, metric="hv_rel")
    with open(stats_dir / "friedman.json", "w", encoding="utf-8") as f:
        json.dump(fr, f, indent=2, default=str)

    # Nemenyi test
    nem = nemenyi_test(
        ranks, solver_order, alpha=alpha,
        friedman_significant=fr["significant"],
    )
    nem_out = {k_: v for k_, v in nem.items() if k_ != "pairwise"}
    with open(stats_dir / "nemenyi.json", "w", encoding="utf-8") as f:
        json.dump(nem_out, f, indent=2, default=str)

    # Nemenyi pairwise CSV
    pw_df = pd.DataFrame(nem["pairwise"])
    pw_df.to_csv(stats_dir / "nemenyi_pairwise.csv", index=False)

    # --- Sensitivity analyses ---
    # S1: complete-case small+medium
    s1 = _run_sensitivity_s1(agg_df, solver_order, alpha)
    with open(stats_dir / "sensitivity_S1.json", "w", encoding="utf-8") as f:
        json.dump(s1, f, indent=2, default=str)

    # S2: without exact solvers (full N=15 complete block for k=6 scalable solvers)
    s2 = _run_sensitivity_s2(summaries, cfg, instance_order, alpha, solver_order=solver_order)
    with open(stats_dir / "sensitivity_S2.json", "w", encoding="utf-8") as f:
        json.dump(s2, f, indent=2, default=str)
    # Save the subset metrics CSV
    if "metrics_subset_path" in s2:
        metrics_subset = compute_metrics_table(
            summaries, cfg,
            solver_subset=s2["solver_subset"],
        )
        metrics_subset.to_csv(stats_dir / "metrics_subset_no_exact.csv", index=False)

    # S3: descriptive by regime
    s3_df = _compute_descriptive_by_regime(agg_df, metrics_df, solver_order)
    s3_df.to_csv(stats_dir / "descriptive_by_regime.csv", index=False)

    # --- Improvement NSGA-III vs NSGA-II ---
    imp = _compute_improvement(agg_df, instance_order)
    with open(stats_dir / "improvement_nsga3_vs_nsga2.json", "w", encoding="utf-8") as f:
        json.dump(imp, f, indent=2, default=str)

    # --- Runtime variability ---
    rv_df = _compute_runtime_variability(metrics_df, solver_order)
    rv_df.to_csv(stats_dir / "runtime_variability.csv", index=False)

    # --- Supplementary tests (IGD+, eps+) on complete blocks ---
    supp_igd = _run_supplementary_test(agg_df, "igd_plus", instance_order, solver_order, alpha)
    with open(stats_dir / "supplementary_igd_plus.json", "w", encoding="utf-8") as f:
        json.dump(supp_igd, f, indent=2, default=str)

    supp_eps = _run_supplementary_test(agg_df, "eps_plus", instance_order, solver_order, alpha)
    with open(stats_dir / "supplementary_eps_plus.json", "w", encoding="utf-8") as f:
        json.dump(supp_eps, f, indent=2, default=str)

    # --- stats_summary.json ---
    n_imputed = 0
    summary = {
        "smoke_run": is_smoke,
        "analysis_design": analysis_design,
        "N": N,
        "k": k,
        "alpha": alpha,
        "n_imputed_cells": n_imputed,
        "n_not_run_cells": n_not_run_cells,
        "n_missing_cells": n_missing_cells,
        "complete_case_instances": eval_instances,
        "excluded_instances_missing": excluded_instances,
        "missing_data_note": missing_note,
        "mean_ranks": {solver_order[j]: round(float(mean_ranks[j]), 6) for j in range(k)},
        "friedman_chi2": fr["chi2"],
        "friedman_p": fr["p"],
        "friedman_significant": fr["significant"],
        "friedman_scipy_agreement": fr.get("scipy_agreement", True),
        "iman_davenport_F": fr["iman_davenport_F"],
        "iman_davenport_p": fr["iman_davenport_p"],
        "nemenyi_CD": nem["CD"],
        "nemenyi_groups": nem["groups"],
        "post_hoc_interpretable": nem["post_hoc_interpretable"],
        "improvement_nsga3_vs_nsga2": imp,
        "sensitivity_S1_agrees": _check_top_group_agreement(
            nem.get("mean_ranks", {}),
            s1.get("nemenyi", {}).get("mean_ranks", {}),
        ),
        "sensitivity_S2_agrees": _check_top_group_agreement(
            nem.get("mean_ranks", {}),
            s2.get("nemenyi", {}).get("mean_ranks", {}),
        ),
        "s2_full_scale_summary": {
            "N": s2.get("N", 0),
            "k": s2.get("k", 0),
            "chi2": s2.get("friedman", {}).get("chi2"),
            "p": s2.get("friedman", {}).get("p"),
            "significant": s2.get("friedman", {}).get("significant"),
            "CD": s2.get("nemenyi", {}).get("CD"),
            "mean_ranks": s2.get("nemenyi", {}).get("mean_ranks", {}),
        },
        "supplementary_igd_plus_significant": supp_igd.get("friedman", {}).get("significant", False),
        "supplementary_eps_plus_significant": supp_eps.get("friedman", {}).get("significant", False),
    }

    with open(stats_dir / "stats_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True, default=str)

    return summary


def _check_top_group_agreement(
    main_ranks: dict[str, float],
    sub_ranks: dict[str, float],
) -> bool | None:
    """Check if the top-ranked solver is the same in both analyses.

    Returns None if either analysis is empty.
    """
    if not main_ranks or not sub_ranks:
        return None
    main_top = min(main_ranks, key=main_ranks.get)
    sub_top = min(sub_ranks, key=sub_ranks.get)
    return main_top == sub_top
