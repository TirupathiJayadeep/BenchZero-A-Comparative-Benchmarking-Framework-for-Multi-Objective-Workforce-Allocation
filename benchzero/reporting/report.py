"""Report generation module for BenchZero.

Coordinates generation of tables, figures, Markdown reports, and README_numbers.md.
See BENCHMARK_DESIGN.md §13 and REPRODUCIBILITY.md §8.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from benchzero.benchmark.manifest import write_integrity_json
from benchzero.errors import ReportError
from benchzero.reporting.figures import (
    plot_figure2_runtime_vs_n,
    plot_figure3_hv_vs_runtime,
    plot_figure4_front_projections,
    plot_figure5_cd_diagram,
)
from benchzero.reporting.tables import (
    generate_table2_solvers,
    generate_table3_metrics,
    generate_table4_ranks,
    generate_table_exact_status,
    generate_table_nemenyi_pairwise,
    generate_table_sensitivity,
)


def _check_raw_files_integrity(run_dir: Path) -> None:
    """Verify that all raw .npz files can be read without corruption (IN-09).

    Raises
    ------
    ReportError
        If any raw file cannot be loaded or is corrupted.
    """
    raw_dir = run_dir / "raw"
    if not raw_dir.exists():
        return

    for npz_path in raw_dir.rglob("*.npz"):
        try:
            with np.load(npz_path) as data:
                _ = data["F"]
                _ = data["feasible"]
        except Exception as e:
            raise ReportError(f"Corrupted raw file '{npz_path}': {e}") from e


def _generate_readme_numbers(
    stats_summary: dict[str, Any],
    report_dir: Path,
) -> Path:
    """Generate report/README_numbers.md documenting stats_summary.json (AC-G-11)."""
    lines = [
        "# README: Mapping of Reported Numbers to Data Sources\n",
        "Every numerical result reported in BenchZero paper tables, text, and figures is strictly",
        "derived from stored execution runs and recorded in `stats/stats_summary.json` or `metrics.csv`.",
        "No constant or paper result is typed by hand (AC-G-8, AC-G-11).\n",
        "## 1. Single Source of Truth: `stats_summary.json` Keys\n",
        "| Key | Description | Target in Report / Paper | Current Value |",
        "|---|---|---|---|",
    ]

    for k, v in sorted(stats_summary.items()):
        val_str = str(v)
        if isinstance(v, float):
            val_str = f"{v:.4f}"
        elif isinstance(v, dict):
            val_str = f"JSON object ({len(v)} keys)"
        elif isinstance(v, list):
            val_str = f"List ({len(v)} items)"
        lines.append(f"| `{k}` | Parameter or computed result | Main text / tables | `{val_str}` |")

    lines.extend([
        "\n## 2. Table and Figure Mappings\n",
        "- **Table 2 (Solver Portfolio)**: Static registry metadata + model guarantee strings from `RESEARCH_SPECIFICATION.md` §5.1.",
        "- **Table 3 (Regime Metrics)**: Aggregated across seeds and instances from `metrics_by_instance_solver.csv`.",
        "- **Table 4 (Friedman Ranks)**: Mean ranks from `stats/mean_ranks.csv`; χ² and p from `stats/friedman.json`.",
        "- **Figure 2 (Runtime Scaling)**: Mean wall-clock runtime vs problem size n from `metrics.csv`.",
        "- **Figure 3 (HV vs Runtime)**: Mean relative HV vs wall-clock runtime on medium instances from `metrics_by_instance_solver.csv`.",
        "- **Figure 4 (Front Projections)**: Stored non-dominated vectors of instance M1 from `raw/M1/<solver>__s*.npz`.",
        "- **Figure 5 (CD Diagram)**: Mean ranks and CD groups from `stats/nemenyi.json`.",
    ])

    out_path = report_dir / "README_numbers.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _generate_summary_markdown(
    run_dir: Path,
    report_dir: Path,
    stats_summary: dict[str, Any],
    is_smoke: bool,
) -> Path:
    """Generate comprehensive summary Markdown report."""
    md_lines = []
    if is_smoke:
        md_lines.append("> **SMOKE RUN — NOT FOR PUBLICATION**\n")

    md_lines.extend([
        "# BenchZero Benchmark Report\n",
        f"**Run directory:** `{run_dir.resolve()}`  ",
        f"**Profile:** `{'smoke' if is_smoke else 'official'}`  \n",
        "## 1. Executive Summary\n",
        f"- Statistical analysis design: `{stats_summary.get('analysis_design', 'complete_case')}`",
        f"- Number of benchmark instances in omnibus test: {stats_summary.get('N', 10)}",
        f"- Number of evaluated solvers: {stats_summary.get('k', 8)}",
        f"- Friedman test statistic χ²: {stats_summary.get('friedman_chi2', 'N/A')}",
        f"- Friedman test p-value: {stats_summary.get('friedman_p', 'N/A')}",
        f"- Significant difference at α = {stats_summary.get('alpha', 0.05)}: **{stats_summary.get('friedman_significant', False)}**",
        f"- Nemenyi Critical Difference CD: {stats_summary.get('nemenyi_CD', 'N/A')}",
        f"- Unexecuted NOT_RUN cells (treated as NaN, excluded rather than imputed): {stats_summary.get('n_not_run_cells', 0)}",
        f"- Number of imputed cells: {stats_summary.get('n_imputed_cells', 0)}\n",
        "## 2. Solver Mean Ranks\n",
        "| Solver | Mean Rank |",
        "|---|---|",
    ])

    mean_ranks = stats_summary.get("mean_ranks", {})
    for s_key, r_val in sorted(mean_ranks.items(), key=lambda item: item[1]):
        md_lines.append(f"| `{s_key}` | {r_val:.2f} |")

    md_lines.extend([
        "\n## 3. Generated Artefacts\n",
        "- Tables: `report/tables/` (CSV and Markdown)",
        "- Figures: `report/figures/` (PNG 300 dpi and PDF)",
        "- Numbers provenance: `report/README_numbers.md`",
    ])

    if not is_smoke:
        md_lines.append("- LaTeX publication tables: `paper_tables/`")

    out_path = report_dir / "report.md"
    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    return out_path


def build_report(
    run_dir: Path,
    is_smoke: bool | None = None,
) -> dict[str, Any]:
    """Build all tables, figures, and documentation for a completed benchmark run.

    Parameters
    ----------
    run_dir : Path
        Directory containing run outputs (metrics.csv, stats/, etc.).
    is_smoke : bool | None, default None
        Whether this is a smoke run. If None, read from manifest.json.
        If True, stamps figures/tables and skips writing paper_tables/.

    Returns
    -------
    dict
        Summary of generated files and paths.

    Raises
    ------
    ReportError
        If required files are missing or raw files are corrupted.
    """
    if not run_dir.exists():
        raise ReportError(f"Run directory not found: {run_dir}")

    # Check raw files for corruption (IN-09)
    _check_raw_files_integrity(run_dir)

    metrics_csv = run_dir / "metrics.csv"
    if not metrics_csv.exists():
        raise ReportError(f"Missing required file: {metrics_csv}")

    agg_csv = run_dir / "metrics_by_instance_solver.csv"
    if not agg_csv.exists():
        raise ReportError(f"Missing required file: {agg_csv}")

    stats_dir = run_dir / "stats"
    if not stats_dir.exists():
        raise ReportError(f"Missing stats directory: {stats_dir}")

    stats_summary_file = stats_dir / "stats_summary.json"
    if not stats_summary_file.exists():
        raise ReportError(f"Missing stats summary file: {stats_summary_file}")

    with open(stats_summary_file, "r", encoding="utf-8") as f:
        stats_summary = json.load(f)

    # Infer is_smoke from manifest if not explicitly specified
    if is_smoke is None:
        is_smoke = False
        manifest_file = run_dir / "manifest.json"
        if manifest_file.exists():
            try:
                with open(manifest_file, "r", encoding="utf-8") as f:
                    manifest_data = json.load(f)
                if manifest_data.get("profile") == "smoke":
                    is_smoke = True
            except (json.JSONDecodeError, OSError):
                is_smoke = False

    # Setup directories
    report_dir = run_dir / "report"
    tables_dir = report_dir / "tables"
    figures_dir = report_dir / "figures"
    report_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    paper_tables_dir = None if is_smoke else (run_dir / "paper_tables")

    # Load dataframes
    metrics_df = pd.read_csv(metrics_csv)
    agg_df = pd.read_csv(agg_csv)

    mean_ranks_csv = stats_dir / "mean_ranks.csv"
    mean_ranks_df = pd.read_csv(mean_ranks_csv) if mean_ranks_csv.exists() else pd.DataFrame()

    friedman_file = stats_dir / "friedman.json"
    friedman_data = json.load(open(friedman_file, "r", encoding="utf-8")) if friedman_file.exists() else {}

    nemenyi_file = stats_dir / "nemenyi.json"
    nemenyi_data = json.load(open(nemenyi_file, "r", encoding="utf-8")) if nemenyi_file.exists() else {}

    pairwise_csv = stats_dir / "nemenyi_pairwise.csv"
    pairwise_df = pd.read_csv(pairwise_csv) if pairwise_csv.exists() else pd.DataFrame()

    # --- Generate Tables ---
    t2_files = generate_table2_solvers(tables_dir, paper_tables_dir, is_smoke=is_smoke)
    t3_files = generate_table3_metrics(agg_df, tables_dir, paper_tables_dir, is_smoke=is_smoke)
    t4_files = generate_table4_ranks(mean_ranks_df, friedman_data, tables_dir, paper_tables_dir, is_smoke=is_smoke)
    t_nem_files = generate_table_nemenyi_pairwise(nemenyi_data, pairwise_df, tables_dir, is_smoke=is_smoke)
    t_sens_files = generate_table_sensitivity(stats_dir, tables_dir, is_smoke=is_smoke)
    t_stat_files = generate_table_exact_status(metrics_df, tables_dir, is_smoke=is_smoke)

    # --- Generate Figures ---
    f2_files = plot_figure2_runtime_vs_n(metrics_df, figures_dir, is_smoke=is_smoke)
    f3_files = plot_figure3_hv_vs_runtime(agg_df, figures_dir, is_smoke=is_smoke)
    f4_files = plot_figure4_front_projections(run_dir, figures_dir, is_smoke=is_smoke)
    f5_files = plot_figure5_cd_diagram(nemenyi_data, mean_ranks_df, figures_dir, is_smoke=is_smoke)

    # --- Generate Documentation ---
    readme_path = _generate_readme_numbers(stats_summary, report_dir)
    report_md_path = _generate_summary_markdown(run_dir, report_dir, stats_summary, is_smoke=is_smoke)

    # Update integrity.json
    write_integrity_json(run_dir)

    return {
        "report_dir": report_dir,
        "is_smoke": is_smoke,
        "tables": {
            "table2": t2_files,
            "table3": t3_files,
            "table4": t4_files,
            "table_nemenyi": t_nem_files,
            "table_sensitivity": t_sens_files,
        },
        "figures": {
            "figure2": f2_files,
            "figure3": f3_files,
            "figure4": f4_files,
            "figure5": f5_files,
        },
        "readme_numbers": readme_path,
        "report_md": report_md_path,
    }
