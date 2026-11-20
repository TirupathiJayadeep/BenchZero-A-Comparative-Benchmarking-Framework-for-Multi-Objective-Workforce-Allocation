"""Reporting and verification package for BenchZero.

Modules:
- tables: generation of Tables 2, 3, 4 and supplementary tables in Markdown/CSV/LaTeX.
- figures: Matplotlib plotting for Figures 2, 3, 4, 5 in PNG and PDF.
- report: full report builder (tables, figures, summary markdown, README_numbers).
- verify: integrity and recomputation verification (CLI exit code 4 on error).
"""

from benchzero.reporting.figures import (
    plot_figure2_runtime_vs_n,
    plot_figure3_hv_vs_runtime,
    plot_figure4_front_projections,
    plot_figure5_cd_diagram,
)
from benchzero.reporting.report import build_report
from benchzero.reporting.tables import (
    generate_table2_solvers,
    generate_table3_metrics,
    generate_table4_ranks,
)
from benchzero.reporting.verify import verify_run

__all__ = [
    "build_report",
    "verify_run",
    "generate_table2_solvers",
    "generate_table3_metrics",
    "generate_table4_ranks",
    "plot_figure2_runtime_vs_n",
    "plot_figure3_hv_vs_runtime",
    "plot_figure4_front_projections",
    "plot_figure5_cd_diagram",
]
