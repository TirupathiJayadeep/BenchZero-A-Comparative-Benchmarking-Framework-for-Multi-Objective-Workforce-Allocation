"""Figure generation for BenchZero reporting using Matplotlib.

Produces Figures 2, 3, 4, 5 in PNG (300 dpi) and PDF formats.
See BENCHMARK_DESIGN.md §13.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SOLVER_DISPLAY = {
    "milp_eps": "MIQCP + ε-constraint",
    "cp_lex": "CP model",
    "greedy_cost": "Greedy-Cost",
    "list_balance": "List-Balance",
    "nsga2": "NSGA-II",
    "nsga3": "NSGA-III",
    "moead": "MOEA/D",
    "saga": "SA-GA",
}

SOLVER_COLORS = {
    "milp_eps": "#1f77b4",
    "cp_lex": "#aec7e8",
    "greedy_cost": "#ff7f0e",
    "list_balance": "#ffbb78",
    "nsga2": "#2ca02c",
    "nsga3": "#d62728",
    "moead": "#9467bd",
    "saga": "#8c564b",
}

SOLVER_MARKERS = {
    "milp_eps": "o",
    "cp_lex": "s",
    "greedy_cost": "^",
    "list_balance": "v",
    "nsga2": "D",
    "nsga3": "P",
    "moead": "X",
    "saga": "*",
}


def _apply_smoke_watermark(fig: plt.Figure) -> None:
    """Stamp 'SMOKE RUN — NOT FOR PUBLICATION' diagonally across figure."""
    fig.text(
        0.5,
        0.5,
        "SMOKE RUN — NOT FOR PUBLICATION",
        fontsize=22,
        color="red",
        alpha=0.25,
        ha="center",
        va="center",
        rotation=30,
        weight="bold",
        transform=fig.transFigure,
    )


# ===========================================================================
# Figure 2: Mean Runtime vs n (log-log)
# ===========================================================================

def plot_figure2_runtime_vs_n(
    metrics_df: pd.DataFrame,
    figures_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Plot Figure 2: Wall-clock runtime vs problem size n on log-log scale."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    fig, ax = plt.subplots(figsize=(8, 5.5))

    # Exclude not_run records
    valid_df = metrics_df[~metrics_df["not_run"] & ~metrics_df["error"]]
    rt_col = (
        "runtime_cpu_s"
        if "runtime_cpu_s" in valid_df.columns and valid_df["runtime_cpu_s"].notna().any()
        else "runtime_wall_s"
    )

    solvers = sorted(valid_df["solver"].unique())
    for s_key in solvers:
        s_df = valid_df[valid_df["solver"] == s_key]
        grouped = s_df.groupby("n")[rt_col].mean().reset_index()
        grouped = grouped.sort_values("n")

        # Filter positive runtimes for log scale
        grouped = grouped[grouped[rt_col] > 0]
        if not grouped.empty:
            ax.plot(
                grouped["n"],
                grouped[rt_col],
                label=SOLVER_DISPLAY.get(s_key, s_key),
                color=SOLVER_COLORS.get(s_key),
                marker=SOLVER_MARKERS.get(s_key, "o"),
                linewidth=1.8,
                markersize=6,
            )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Number of workers $n$ (log scale)", fontsize=11)
    y_label = (
        "Mean active CPU runtime (s, log scale)"
        if rt_col == "runtime_cpu_s"
        else "Mean wall-clock runtime (s, log scale)"
    )
    ax.set_ylabel(y_label, fontsize=11)
    ax.set_title("Figure 2: Computational Scaling across Problem Sizes", fontsize=12, pad=10)
    ax.grid(True, which="both", linestyle="--", alpha=0.5)
    ax.legend(loc="upper left", framealpha=0.9, fontsize=9)

    if is_smoke:
        _apply_smoke_watermark(fig)

    fig.tight_layout()
    png_path = figures_dir / "figure2_runtime_vs_n.png"
    pdf_path = figures_dir / "figure2_runtime_vs_n.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)

    out_files["png"] = png_path
    out_files["pdf"] = pdf_path
    return out_files


# ===========================================================================
# Figure 3: HV vs Runtime for Medium Instances
# ===========================================================================

def plot_figure3_hv_vs_runtime(
    agg_df: pd.DataFrame,
    figures_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Plot Figure 3: Relative HV vs wall-clock runtime for medium instances."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    fig, ax = plt.subplots(figsize=(8, 5.5))

    # Filter medium instances and valid runtimes
    m_df = agg_df[(agg_df["regime"] == "medium") & ~agg_df["not_run"] & agg_df["hv_rel"].notna()]
    rt_col = (
        "runtime_cpu_s"
        if "runtime_cpu_s" in m_df.columns and m_df["runtime_cpu_s"].notna().any()
        else "runtime_wall_s"
    )

    if not m_df.empty:
        solvers = sorted(m_df["solver"].unique())
        for s_key in solvers:
            s_data = m_df[m_df["solver"] == s_key]
            mean_rt = float(s_data[rt_col].mean())
            if not np.isfinite(mean_rt) or mean_rt <= 0:
                continue
            mean_hv = float(s_data["hv_rel"].mean())
            std_hv = float(s_data["hv_rel_std"].mean())

            ax.errorbar(
                mean_rt,
                mean_hv,
                yerr=std_hv,
                fmt=SOLVER_MARKERS.get(s_key, "o"),
                color=SOLVER_COLORS.get(s_key),
                label=SOLVER_DISPLAY.get(s_key, s_key),
                markersize=8,
                capsize=4,
                alpha=0.9,
            )

    ax.set_xscale("log")
    x_label = (
        "Mean active CPU runtime (s, log scale)"
        if rt_col == "runtime_cpu_s"
        else "Mean wall-clock runtime (s, log scale)"
    )
    ax.set_xlabel(x_label, fontsize=11)
    ax.set_ylabel("Mean relative hypervolume $HV_{rel}$", fontsize=11)
    ax.set_ylim(-0.05, 1.05)
    ax.set_title("Figure 3: Runtime–Quality Trade-Off on Medium Instances", fontsize=12, pad=10)
    ax.grid(True, which="both", linestyle="--", alpha=0.5)
    handles, labels = ax.get_legend_handles_labels()
    if labels:
        ax.legend(loc="lower right", framealpha=0.9, fontsize=9)

    if is_smoke:
        _apply_smoke_watermark(fig)

    fig.tight_layout()
    png_path = figures_dir / "figure3_hv_vs_runtime.png"
    pdf_path = figures_dir / "figure3_hv_vs_runtime.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)

    out_files["png"] = png_path
    out_files["pdf"] = pdf_path
    return out_files


# ===========================================================================
# Figure 4: Front Projections for Instance M1
# ===========================================================================

def plot_figure4_front_projections(
    run_dir: Path,
    figures_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Plot Figure 4: f1 (cost) vs f2 (workload std) projection for instance M1."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    fig, ax = plt.subplots(figsize=(8, 5.5))

    # Solvers named in paper legend for Figure 4: milp_eps, nsga3, greedy_cost, list_balance
    target_solvers = ["milp_eps", "nsga3", "greedy_cost", "list_balance"]
    raw_m1_dir = run_dir / "raw" / "M1"

    plotted_any = False

    if raw_m1_dir.exists():
        for s_key in target_solvers:
            # Look for npz files matching solver
            npz_files = list(raw_m1_dir.glob(f"{s_key}__s*.npz"))
            all_F: list[np.ndarray] = []
            all_F_pen: list[np.ndarray] = []
            for npz_path in npz_files:
                try:
                    with np.load(npz_path) as data:
                        F = data["F"]
                        feas = data["feasible"]
                        if len(feas) > 0 and np.any(feas):
                            all_F.append(F[feas])
                        elif len(F) > 0:
                            all_F_pen.append(F)
                except (KeyError, OSError, ValueError):
                    continue

            if all_F:
                merged_F = np.vstack(all_F)
                # f1 is col 0, f2 is col 1
                ax.scatter(
                    merged_F[:, 0],
                    merged_F[:, 1],
                    label=SOLVER_DISPLAY.get(s_key, s_key),
                    color=SOLVER_COLORS.get(s_key),
                    marker=SOLVER_MARKERS.get(s_key, "o"),
                    s=40,
                    alpha=0.8,
                )
                plotted_any = True
            elif all_F_pen:
                merged_F = np.vstack(all_F_pen)
                ax.scatter(
                    merged_F[:, 0],
                    merged_F[:, 1],
                    label=f"{SOLVER_DISPLAY.get(s_key, s_key)} (f4 > 0)",
                    color=SOLVER_COLORS.get(s_key),
                    marker="x",
                    s=45,
                    alpha=0.75,
                )
                plotted_any = True

    if not plotted_any:
        # Fallback for smoke run where M1 might not have finished or have empty fronts
        ax.text(
            0.5, 0.5,
            "No feasible points found on M1 for selected solvers",
            ha="center", va="center", transform=ax.transAxes, fontsize=11, color="gray",
        )

    ax.set_xlabel("Objective $f_1$: Total Labor Cost (currency units)", fontsize=11)
    ax.set_ylabel("Objective $f_2$: Workload Standard Deviation (hours)", fontsize=11)
    ax.set_title("Figure 4: Non-Dominated Fronts on Instance M1 ($f_1$ vs $f_2$)", fontsize=12, pad=10)
    ax.grid(True, linestyle="--", alpha=0.5)
    if plotted_any:
        ax.legend(loc="upper right", framealpha=0.9, fontsize=9)

    if is_smoke:
        _apply_smoke_watermark(fig)

    fig.tight_layout()
    png_path = figures_dir / "figure4_front_projections.png"
    pdf_path = figures_dir / "figure4_front_projections.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)

    out_files["png"] = png_path
    out_files["pdf"] = pdf_path
    return out_files


# ===========================================================================
# Figure 5: Critical Difference Diagram
# ===========================================================================

def plot_figure5_cd_diagram(
    nemenyi_data: dict[str, Any],
    mean_ranks_df: pd.DataFrame,
    figures_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Plot Figure 5: Demšar Critical Difference (CD) diagram without label overlap."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    fig, ax = plt.subplots(figsize=(9.5, 5.0))

    cd = float(nemenyi_data.get("CD", 2.711))
    groups = nemenyi_data.get("groups", [])
    k = len(mean_ranks_df) if not mean_ranks_df.empty else 8

    # Sort solvers by mean rank ascending (best rank 1 on left)
    df_sorted = mean_ranks_df.sort_values("mean_rank", kind="stable").reset_index(drop=True)

    # Wide x margins for collision-free side-aligned Demšar labels
    left_label_x = 0.25
    right_label_x = float(k) + 0.75
    x_min, x_max = left_label_x - 2.35, right_label_x + 2.35
    y_axis = 1.0

    # Draw main horizontal axis line
    ax.plot([1.0, float(k)], [y_axis, y_axis], color="black", linewidth=1.5)

    # Ticks on the rank axis
    for r in range(1, k + 1):
        ax.plot([r, r], [y_axis - 0.05, y_axis + 0.05], color="black", linewidth=1.0)
        ax.text(r, y_axis + 0.11, str(r), ha="center", va="bottom", fontsize=10)

    # Draw CD bar above axis
    cd_start = 1.0
    cd_end = min(1.0 + cd, float(k))
    cd_y = y_axis + 0.52
    ax.plot([cd_start, cd_end], [cd_y, cd_y], color="navy", linewidth=2.5)
    ax.plot([cd_start, cd_start], [cd_y - 0.07, cd_y + 0.07], color="navy", linewidth=2.0)
    ax.plot([cd_end, cd_end], [cd_y - 0.07, cd_y + 0.07], color="navy", linewidth=2.0)
    ax.text(
        (cd_start + cd_end) / 2.0,
        cd_y + 0.09,
        f"CD = {cd:.3f}",
        ha="center",
        va="bottom",
        fontsize=10,
        color="navy",
        weight="bold",
    )

    solver_positions: dict[str, float] = {
        str(row["solver"]): float(row["mean_rank"]) for _, row in df_sorted.iterrows()
    }

    # Draw clique/significance bars in reserved band directly beneath the axis
    n_groups = sum(1 for g in groups if len(g) > 1)
    bar_band_top = y_axis - 0.16
    bar_step = 0.09
    drawn_idx = 0
    for grp in groups:
        if len(grp) > 1:
            grp_ranks = [solver_positions[s] for s in grp if s in solver_positions]
            if grp_ranks:
                b_y = bar_band_top - drawn_idx * bar_step
                ax.plot([min(grp_ranks), max(grp_ranks)], [b_y, b_y], color="crimson", linewidth=3.0, alpha=0.85)
                drawn_idx += 1

    # Demšar left/right split with vertical-then-horizontal elbow connectors
    # Left half: indices 0 .. n_left-1 top-to-bottom -> lines never cross
    # Right half: indices k-1 down to n_left top-to-bottom -> lines never cross
    n_left = (k + 1) // 2
    first_label_y = bar_band_top - max(drawn_idx, 1) * bar_step - 0.18
    row_step = 0.25

    for row_i in range(n_left):
        row = df_sorted.iloc[row_i]
        s_key = str(row["solver"])
        rank_val = float(row["mean_rank"])
        disp_name = SOLVER_DISPLAY.get(s_key, s_key)
        y_row = first_label_y - row_i * row_step
        ax.plot([rank_val, rank_val, left_label_x + 0.08], [y_axis, y_row, y_row], color="dimgray", linewidth=0.9)
        ax.plot(rank_val, y_axis, marker="o", color="black", markersize=4)
        ax.text(
            left_label_x,
            y_row,
            f"{disp_name} ({rank_val:.2f})",
            ha="right",
            va="center",
            fontsize=9,
        )

    right_indices = list(range(k - 1, n_left - 1, -1))
    for row_i, idx in enumerate(right_indices):
        row = df_sorted.iloc[idx]
        s_key = str(row["solver"])
        rank_val = float(row["mean_rank"])
        disp_name = SOLVER_DISPLAY.get(s_key, s_key)
        y_row = first_label_y - row_i * row_step
        ax.plot([rank_val, rank_val, right_label_x - 0.08], [y_axis, y_row, y_row], color="dimgray", linewidth=0.9)
        ax.plot(rank_val, y_axis, marker="o", color="black", markersize=4)
        ax.text(
            right_label_x,
            y_row,
            f"{disp_name} ({rank_val:.2f})",
            ha="left",
            va="center",
            fontsize=9,
        )

    n_rows_max = max(n_left, len(right_indices), 1)
    y_bottom = first_label_y - (n_rows_max - 1) * row_step - 0.25

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_bottom, y_axis + 0.85)
    ax.axis("off")
    ax.set_title("Figure 5: Nemenyi Critical Difference Diagram (α = 0.05)", fontsize=12, pad=12)

    if is_smoke:
        _apply_smoke_watermark(fig)

    fig.tight_layout()
    png_path = figures_dir / "figure5_cd_diagram.png"
    pdf_path = figures_dir / "figure5_cd_diagram.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)

    out_files["png"] = png_path
    out_files["pdf"] = pdf_path
    return out_files
