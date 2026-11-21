"""Integration test for the smoke pipeline (IN-01).

See TESTING_STRATEGY.md §6 and ACCEPTANCE_CRITERIA.md AC-G-2.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pandas as pd
import pytest


@pytest.mark.slow
@pytest.mark.integration
def test_in01_smoke_pipeline():
    """IN-01: Run full smoke pipeline and verify all generated artefacts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir) / "smoke_run"

        # Run benchzero all --smoke
        cmd = [
            sys.executable,
            "-m",
            "benchzero",
            "all",
            "--smoke",
            "--out",
            str(out_dir),
            "--force",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"Command failed ({res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

        # 1. Manifest
        manifest_path = out_dir / "manifest.json"
        assert manifest_path.exists(), "manifest.json missing"
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        assert manifest.get("profile") == "smoke"
        assert manifest.get("exit_code") == 0

        # 2. Config used and integrity
        assert (out_dir / "config_used.json").exists()
        assert (out_dir / "integrity.json").exists()

        # 3. Runs index
        index_path = out_dir / "runs_index.csv"
        assert index_path.exists()
        index_df = pd.read_csv(index_path)
        assert len(index_df) == 24  # 3 instances x 8 solvers = 24 records

        # 4. Metrics
        metrics_path = out_dir / "metrics.csv"
        assert metrics_path.exists()
        metrics_df = pd.read_csv(metrics_path)
        assert len(metrics_df) == len(index_df)

        agg_path = out_dir / "metrics_by_instance_solver.csv"
        assert agg_path.exists()

        # 5. Stats
        stats_dir = out_dir / "stats"
        assert stats_dir.exists()
        assert (stats_dir / "stats_summary.json").exists()
        assert (stats_dir / "rank_matrix.csv").exists()
        assert (stats_dir / "mean_ranks.csv").exists()
        assert (stats_dir / "friedman.json").exists()
        assert (stats_dir / "nemenyi.json").exists()

        # 6. Report tables & figures
        report_dir = out_dir / "report"
        assert report_dir.exists()
        tables_dir = report_dir / "tables"
        assert (tables_dir / "table2_solvers.csv").exists()
        assert (tables_dir / "table3_metrics.csv").exists()
        assert (tables_dir / "table4_ranks.csv").exists()

        figures_dir = report_dir / "figures"
        assert (figures_dir / "figure2_runtime_vs_n.png").exists()
        assert (figures_dir / "figure2_runtime_vs_n.pdf").exists()
        assert (figures_dir / "figure3_hv_vs_runtime.png").exists()
        assert (figures_dir / "figure4_front_projections.png").exists()
        assert (figures_dir / "figure5_cd_diagram.png").exists()

        # 7. Documentation and smoke stamp
        report_md = report_dir / "report.md"
        assert report_md.exists()
        md_content = report_md.read_text(encoding="utf-8")
        assert "SMOKE RUN — NOT FOR PUBLICATION" in md_content

        readme_numbers = report_dir / "README_numbers.md"
        assert readme_numbers.exists()

        # 8. paper_tables/ MUST NOT exist for smoke runs
        assert not (out_dir / "paper_tables").exists()

        # 9. CLI verify subcommand must pass
        verify_cmd = [
            sys.executable,
            "-m",
            "benchzero",
            "verify",
            "--run-dir",
            str(out_dir),
        ]
        res_ver = subprocess.run(verify_cmd, capture_output=True, text=True)
        assert res_ver.returncode == 0, f"Verify failed:\n{res_ver.stderr}"
