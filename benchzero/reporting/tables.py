"""Table generation for BenchZero reporting.

Generates Tables 2, 3, 4 and supplementary tables in Markdown, CSV, and LaTeX.
See BENCHMARK_DESIGN.md §13 and RESEARCH_SPECIFICATION.md §5.1.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _escape_latex(s: str) -> str:
    """Escape special LaTeX characters in strings."""
    return (
        s.replace("\\", "\\textbackslash{}")
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("$", "\\$")
        .replace("#", "\\#")
        .replace("_", "\\_")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("~", "\\textasciitilde{}")
        .replace("^", "\\textasciicircum{}")
        .replace("ε", "$\\epsilon$")
        .replace("—", "---")
    )


# ===========================================================================
# Table 2: Solver Portfolio
# ===========================================================================

TABLE2_DATA = [
    {
        "key": "milp_eps",
        "solver": "MIQCP + ε-constraint",
        "family": "exact",
        "mechanism": "Augmented ε-constraint (7×7 grid) over exact MIQCP/SOCP f2 formulation (single-threaded SCIP)",
        "model": "exact_miqcp_eps",
        "guarantee": "optimal for model exact_miqcp_eps at discretized grid points",
    },
    {
        "key": "cp_lex",
        "solver": "CP model",
        "family": "exact",
        "mechanism": "Lexicographic single-threaded CP-SAT over 6 permutations of quantized (f1, f2^2, f3)",
        "model": "cp_true_std_quantized",
        "guarantee": "optimal for model cp_true_std_quantized only",
    },
    {
        "key": "greedy_cost",
        "solver": "Greedy-Cost",
        "family": "heuristic",
        "mechanism": "Demand-descending assignment choosing cheapest available eligible workers (index tie-break)",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
    {
        "key": "list_balance",
        "solver": "List-Balance",
        "family": "heuristic",
        "mechanism": "Longest-work-first priority list with least-loaded worker selection",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
    {
        "key": "nsga2",
        "solver": "NSGA-II",
        "family": "metaheuristic",
        "mechanism": "4D non-dominated sorting genetic algorithm II with feasibility-first domination",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
    {
        "key": "nsga3",
        "solver": "NSGA-III",
        "family": "metaheuristic",
        "mechanism": "4D Riesz s-energy reference-direction NSGA-III (N=100, feasibility-first)",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
    {
        "key": "moead",
        "solver": "MOEA/D",
        "family": "metaheuristic",
        "mechanism": "4D MOEA/D Tchebycheff decomposition (N=100 Riesz s-energy weights, feasibility-first)",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
    {
        "key": "saga",
        "solver": "SA-GA",
        "family": "metaheuristic",
        "mechanism": "4D hybrid simulated annealing and genetic algorithm (N=100 Riesz s-energy weights)",
        "model": "none",
        "guarantee": "no optimality guarantee",
    },
]


def generate_table2_solvers(
    tables_dir: Path,
    paper_tables_dir: Path | None = None,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate Table 2 (Solver portfolio) in CSV, Markdown, and optionally LaTeX."""
    df = pd.DataFrame(TABLE2_DATA)
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    # CSV
    csv_path = tables_dir / "table2_solvers.csv"
    df.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    # Markdown
    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append("# Table 2: Benchmark Solver Portfolio\n")
    md_lines.append("| Key | Solver | Family | Mechanism | Model Solved | Optimality Guarantee |")
    md_lines.append("|---|---|---|---|---|---|")
    for r in TABLE2_DATA:
        md_lines.append(
            f"| `{r['key']}` | {r['solver']} | {r['family']} | {r['mechanism']} | `{r['model']}` | *{r['guarantee']}* |"
        )
    md_path = tables_dir / "table2_solvers.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    # LaTeX (only if not smoke and paper_tables_dir provided)
    if not is_smoke and paper_tables_dir is not None:
        paper_tables_dir.mkdir(parents=True, exist_ok=True)
        tex_lines = [
            "\\begin{table*}[t]",
            "\\centering",
            "\\caption{Benchmark Solver Portfolio, mechanisms, and models.}",
            "\\label{tab:solvers}",
            "\\begin{tabular}{llllll}",
            "\\toprule",
            "Key & Solver & Family & Mechanism & Model & Guarantee \\\\",
            "\\midrule",
        ]
        for r in TABLE2_DATA:
            k = _escape_latex(r["key"])
            s = _escape_latex(r["solver"])
            f = _escape_latex(r["family"])
            m = _escape_latex(r["mechanism"])
            mod = _escape_latex(r["model"])
            g = _escape_latex(r["guarantee"])
            tex_lines.append(f"\\texttt{{{k}}} & {s} & {f} & {m} & \\texttt{{{mod}}} & \\textit{{{g}}} \\\\")
        tex_lines.extend([
            "\\bottomrule",
            "\\end{tabular}",
            "\\end{table*}",
        ])
        tex_path = paper_tables_dir / "table2_solvers.tex"
        tex_path.write_text("\n".join(tex_lines), encoding="utf-8")
        out_files["tex"] = tex_path

    return out_files


# ===========================================================================
# Table 3: Indicators and Runtime by Regime
# ===========================================================================

def generate_table3_metrics(
    agg_df: pd.DataFrame,
    tables_dir: Path,
    paper_tables_dir: Path | None = None,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate Table 3 (Indicators and runtime by regime).

    Aggregates metrics across instances per regime and solver.
    """
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    solver_order = [r["key"] for r in TABLE2_DATA]
    display_names = {r["key"]: r["solver"] for r in TABLE2_DATA}
    regimes = ["small", "medium", "large"]

    rows = []
    for regime in regimes:
        r_df = agg_df[agg_df["regime"] == regime]
        for s_key in solver_order:
            s_df = r_df[r_df["solver"] == s_key]
            if s_df.empty:
                continue

            all_not_run = bool(s_df["not_run"].all())

            if all_not_run:
                rows.append({
                    "regime": regime,
                    "solver_key": s_key,
                    "solver": display_names[s_key],
                    "hv_rel_mean": np.nan,
                    "hv_rel_std": np.nan,
                    "igd_plus_mean": np.nan,
                    "eps_plus_mean": np.nan,
                    "spread_mean": np.nan,
                    "feasibility_rate_mean": np.nan,
                    "runtime_cpu_mean": np.nan,
                    "runtime_wall_mean": np.nan,
                    "not_run": True,
                })
            else:
                exec_df = s_df[~s_df["not_run"]] if "not_run" in s_df.columns else s_df
                cpu_mean = (
                    float(exec_df["runtime_cpu_s"].mean())
                    if "runtime_cpu_s" in exec_df.columns and not exec_df.empty
                    else np.nan
                )
                rows.append({
                    "regime": regime,
                    "solver_key": s_key,
                    "solver": display_names[s_key],
                    "hv_rel_mean": float(exec_df["hv_rel"].mean()),
                    "hv_rel_std": float(exec_df["hv_rel_std"].mean()),
                    "igd_plus_mean": float(exec_df["igd_plus"].mean()),
                    "eps_plus_mean": float(exec_df["eps_plus"].mean()),
                    "spread_mean": float(exec_df["spread"].mean()),
                    "feasibility_rate_mean": float(exec_df["feasibility_rate"].mean()),
                    "runtime_cpu_mean": cpu_mean,
                    "runtime_wall_mean": float(exec_df["runtime_wall_s"].mean()),
                    "not_run": False,
                })

    df3 = pd.DataFrame(rows)

    # CSV
    csv_path = tables_dir / "table3_metrics.csv"
    df3.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    # Helper for formatting
    def _fmt(val: float, dec: int) -> str:
        if np.isnan(val):
            return "—"
        return f"{val:.{dec}f}"

    # Markdown
    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append("# Table 3: Performance Indicators and Runtime by Regime\n")
    md_lines.append("| Regime | Solver | Rel. HV (mean ± std) | IGD⁺ | ε⁺ | Spread Δ | Feasibility | CPU (s) | Wall (s) |")
    md_lines.append("|---|---|---|---|---|---|---|---|---|")
    for _, r in df3.iterrows():
        if r["not_run"]:
            hv_str = "—"
            igd_str = "—"
            eps_str = "—"
            sp_str = "—"
            feas_str = "—"
            cpu_str = "—"
            rt_str = "—"
        else:
            hv_str = f"{r['hv_rel_mean']:.3f} ± {r['hv_rel_std']:.3f}" if not np.isnan(r["hv_rel_mean"]) else "—"
            igd_str = _fmt(r["igd_plus_mean"], 3)
            eps_str = _fmt(r["eps_plus_mean"], 3)
            sp_str = _fmt(r["spread_mean"], 3)
            feas_str = f"{r['feasibility_rate_mean'] * 100:.1f}%" if not np.isnan(r["feasibility_rate_mean"]) else "—"
            cpu_str = _fmt(r["runtime_cpu_mean"], 2)
            rt_str = _fmt(r["runtime_wall_mean"], 2)
        md_lines.append(
            f"| {r['regime'].capitalize()} | {r['solver']} | {hv_str} | {igd_str} | {eps_str} | {sp_str} | {feas_str} | {cpu_str} | {rt_str} |"
        )
    md_lines.append(
        "\n*Note: '—' denotes either unexecuted NOT_RUN configurations (exact solvers on Large per Decision D12) "
        "or undefined distance indicators when an executed solver yields 0 feasible solutions (e.g., CP model on Medium).*"
    )
    md_path = tables_dir / "table3_metrics.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    # LaTeX (only if not smoke)
    if not is_smoke and paper_tables_dir is not None:
        paper_tables_dir.mkdir(parents=True, exist_ok=True)
        tex_lines = [
            "\\begin{table*}[t]",
            "\\centering",
            "\\caption{Quality indicators and active CPU / wall-clock runtimes across scale regimes (seed means).}",
            "\\label{tab:regime_metrics}",
            "\\begin{tabular}{llccccccc}",
            "\\toprule",
            "Regime & Solver & Rel. HV & $\\text{IGD}^+$ & $\\epsilon^+$ & Spread $\\Delta$ & Feas. (\\%) & CPU (s) & Wall (s) \\\\",
            "\\midrule",
        ]
        curr_regime = ""
        for _, r in df3.iterrows():
            if curr_regime != r["regime"]:
                if curr_regime != "":
                    tex_lines.append("\\midrule")
                curr_regime = r["regime"]
                reg_col = curr_regime.capitalize()
            else:
                reg_col = ""

            s_name = _escape_latex(r["solver"])
            if r["not_run"]:
                tex_lines.append(f"{reg_col} & {s_name} & --- & --- & --- & --- & --- & --- & --- \\\\")
            else:
                hv_str = f"${r['hv_rel_mean']:.3f} \\pm {r['hv_rel_std']:.3f}$" if not np.isnan(r["hv_rel_mean"]) else "---"
                igd_str = _fmt(r["igd_plus_mean"], 3).replace("—", "---")
                eps_str = _fmt(r["eps_plus_mean"], 3).replace("—", "---")
                sp_str = _fmt(r["spread_mean"], 3).replace("—", "---")
                feas_str = f"{r['feasibility_rate_mean'] * 100:.1f}" if not np.isnan(r["feasibility_rate_mean"]) else "---"
                cpu_str = _fmt(r["runtime_cpu_mean"], 2).replace("—", "---")
                rt_str = _fmt(r["runtime_wall_mean"], 2).replace("—", "---")
                tex_lines.append(
                    f"{reg_col} & {s_name} & {hv_str} & {igd_str} & {eps_str} & {sp_str} & {feas_str} & {cpu_str} & {rt_str} \\\\"
                )
        tex_lines.extend([
            "\\bottomrule",
            "\\end{tabular}",
            "\\end{table*}",
        ])
        tex_path = paper_tables_dir / "table3_metrics.tex"
        tex_path.write_text("\n".join(tex_lines), encoding="utf-8")
        out_files["tex"] = tex_path

    return out_files


# ===========================================================================
# Table 4: Mean Friedman Ranks
# ===========================================================================

def generate_table4_ranks(
    mean_ranks_df: pd.DataFrame,
    friedman_data: dict[str, Any],
    tables_dir: Path,
    paper_tables_dir: Path | None = None,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate Table 4 (Mean Friedman ranks and test summary)."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    display_names = {r["key"]: r["solver"] for r in TABLE2_DATA}
    family_map = {r["key"]: r["family"] for r in TABLE2_DATA}

    df = mean_ranks_df.copy()
    df["display_name"] = df["solver"].map(lambda k: display_names.get(k, k))
    df["family"] = df["solver"].map(lambda k: family_map.get(k, ""))

    # CSV
    csv_path = tables_dir / "table4_ranks.csv"
    df.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    chi2 = friedman_data.get("chi2", float("nan"))
    df_val = friedman_data.get("df", 7)
    p_val = friedman_data.get("p", "N/A")
    N = friedman_data.get("N", 15)
    k = friedman_data.get("k", 8)

    # Markdown
    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append("# Table 4: Friedman Mean Ranks (Relative Hypervolume)\n")
    md_lines.append(f"*Friedman test: N = {N}, k = {k}, χ² = {chi2:.2f}, df = {df_val}, p = {p_val}*\n")
    md_lines.append("| Rank | Solver | Family | Mean Rank |")
    md_lines.append("|---|---|---|---|")
    for _, r in df.iterrows():
        md_lines.append(f"| {int(r['order'])} | {r['display_name']} | {r['family']} | {r['mean_rank']:.2f} |")
    md_lines.append(
        "\n*Note: Solvers ranked by relative hypervolume over complete paired instances (higher = better; rank 1 = best). "
        "Zero cells were imputed; unexecuted NOT_RUN observations (e.g. exact solvers on Large) are excluded rather than ranked last.*"
    )
    md_path = tables_dir / "table4_ranks.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    # LaTeX (only if not smoke)
    if not is_smoke and paper_tables_dir is not None:
        paper_tables_dir.mkdir(parents=True, exist_ok=True)
        tex_lines = [
            "\\begin{table}[t]",
            "\\centering",
            f"\\caption{{Mean Friedman ranks by relative hypervolume ($N = {N}$, $k = {k}$, $\\chi^2 = {chi2:.2f}$, $p = {p_val}$).}}",
            "\\label{tab:friedman_ranks}",
            "\\begin{tabular}{cllc}",
            "\\toprule",
            "Order & Solver & Family & Mean Rank \\\\",
            "\\midrule",
        ]
        for _, r in df.iterrows():
            s_name = _escape_latex(r["display_name"])
            f_name = _escape_latex(r["family"])
            tex_lines.append(f"{int(r['order'])} & {s_name} & {f_name} & {r['mean_rank']:.2f} \\\\")
        tex_lines.extend([
            "\\bottomrule",
            "\\end{tabular}",
            "\\end{table}",
        ])
        tex_path = paper_tables_dir / "table4_ranks.tex"
        tex_path.write_text("\n".join(tex_lines), encoding="utf-8")
        out_files["tex"] = tex_path

    return out_files


# ===========================================================================
# Supplementary Tables
# ===========================================================================

def generate_table_nemenyi_pairwise(
    nemenyi_data: dict[str, Any],
    pairwise_df: pd.DataFrame,
    tables_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate Nemenyi pairwise comparisons table."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    csv_path = tables_dir / "table_nemenyi_pairwise.csv"
    pairwise_df.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    display_names = {r["key"]: r["solver"] for r in TABLE2_DATA}
    cd_val = nemenyi_data.get("CD", float("nan"))
    alpha = nemenyi_data.get("alpha", 0.05)

    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append(f"# Supplementary Table: Nemenyi Pairwise Comparisons (CD = {cd_val:.3f}, α = {alpha})\n")
    md_lines.append("| Solver A | Solver B | |ΔR| | p-value | Significant? |")
    md_lines.append("|---|---|---|---|---|")
    for _, r in pairwise_df.iterrows():
        s_a = display_names.get(r["solver_a"], r["solver_a"])
        s_b = display_names.get(r["solver_b"], r["solver_b"])
        sig_str = "**Yes**" if r["significant"] else "No"
        md_lines.append(f"| {s_a} | {s_b} | {r['abs_rank_diff']:.2f} | {r['p']:.3e} | {sig_str} |")

    md_path = tables_dir / "table_nemenyi_pairwise.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    return out_files


def generate_table_sensitivity(
    stats_dir: Path,
    tables_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate sensitivity analyses summary table (S1, S2, S3)."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    rows = []
    # Main
    friedman_file = stats_dir / "friedman.json"
    nemenyi_file = stats_dir / "nemenyi.json"
    if friedman_file.exists() and nemenyi_file.exists():
        with open(friedman_file, "r", encoding="utf-8") as f:
            f_main = json.load(f)
        with open(nemenyi_file, "r", encoding="utf-8") as f:
            n_main = json.load(f)
        main_N = f_main.get("N", 10)
        main_k = f_main.get("k", 8)
        rows.append({
            "analysis": f"Main (complete-case, N={main_N}, k={main_k})",
            "N": main_N,
            "k": main_k,
            "chi2": f_main.get("chi2", float("nan")),
            "p": f_main.get("p", "N/A"),
            "CD": n_main.get("CD", float("nan")),
            "imputation": "None (complete paired blocks; 0 cells imputed)",
        })

    # S1
    s1_file = stats_dir / "sensitivity_S1.json"
    if s1_file.exists():
        with open(s1_file, "r", encoding="utf-8") as f:
            s1 = json.load(f)
        fr = s1.get("friedman", {})
        nem = s1.get("nemenyi", {})
        rows.append({
            "analysis": "S1 (complete-case, S1–S5, M1–M5)",
            "N": s1.get("N", 10),
            "k": s1.get("k", 8),
            "chi2": fr.get("chi2", float("nan")),
            "p": fr.get("p", "N/A"),
            "CD": nem.get("CD", float("nan")),
            "imputation": "None (complete cases only)",
        })

    # S2
    s2_file = stats_dir / "sensitivity_S2.json"
    if s2_file.exists():
        with open(s2_file, "r", encoding="utf-8") as f:
            s2 = json.load(f)
        fr = s2.get("friedman", {})
        nem = s2.get("nemenyi", {})
        rows.append({
            "analysis": "S2 (without exact solvers, N=15)",
            "N": s2.get("N", 15),
            "k": s2.get("k", 6),
            "chi2": fr.get("chi2", float("nan")),
            "p": fr.get("p", "N/A"),
            "CD": nem.get("CD", float("nan")),
            "imputation": "None (recomputed reference fronts)",
        })

    df = pd.DataFrame(rows)
    csv_path = tables_dir / "table_sensitivity.csv"
    df.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append("# Supplementary Table: Sensitivity Analysis Comparison\n")
    md_lines.append("| Analysis | N | k | χ² | p-value | CD | Imputation Handling |")
    md_lines.append("|---|---|---|---|---|---|---|")
    for _, r in df.iterrows():
        c2 = f"{r['chi2']:.2f}" if not pd.isna(r['chi2']) else "—"
        cd = f"{r['CD']:.3f}" if not pd.isna(r['CD']) else "—"
        md_lines.append(f"| {r['analysis']} | {r['N']} | {r['k']} | {c2} | {r['p']} | {cd} | {r['imputation']} |")

    md_path = tables_dir / "table_sensitivity.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    return out_files


def generate_table_exact_status(
    metrics_df: pd.DataFrame,
    tables_dir: Path,
    is_smoke: bool = False,
) -> dict[str, Path]:
    """Generate exact solver run status breakdown."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    out_files: dict[str, Path] = {}

    exact_df = metrics_df[metrics_df["solver"].isin(["milp_eps", "cp_lex"])]
    if exact_df.empty:
        status_df = pd.DataFrame(columns=["solver", "status", "count"])
    else:
        status_df = (
            exact_df.groupby(["solver", "status"])
            .size()
            .reset_index(name="count")
        )

    csv_path = tables_dir / "table_exact_status.csv"
    status_df.to_csv(csv_path, index=False)
    out_files["csv"] = csv_path

    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")
    md_lines.append("# Supplementary Table: Exact Solver Status Counts\n")
    md_lines.append("| Solver | Status | Count |")
    md_lines.append("|---|---|---|")
    for _, r in status_df.iterrows():
        md_lines.append(f"| `{r['solver']}` | `{r['status']}` | {r['count']} |")

    md_path = tables_dir / "table_exact_status.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    out_files["md"] = md_path

    return out_files

