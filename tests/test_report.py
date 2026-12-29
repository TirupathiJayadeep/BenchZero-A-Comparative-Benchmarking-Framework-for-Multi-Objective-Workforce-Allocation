"""Tests for reporting and verification (Phase 13).

Covers:
- IN-09: report fails with ReportError naming the file when a raw file is corrupted.
- IN-11: verify passes on untouched run and fails (exit code 4) when a raw file is altered.
- AC-P13-1: report generates all required tables and figures.
- AC-P13-2: smoke stamp rule (paper_tables/ absent for smoke, present for official).
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd
import pytest

from benchzero.benchmark.manifest import write_integrity_json, write_manifest
from benchzero.benchmark.storage import save_run
from benchzero.config import ExperimentConfig
from benchzero.errors import ReportError
from benchzero.instance.instance import WAPInstance
from benchzero.reporting.report import build_report
from benchzero.reporting.verify import verify_run
from benchzero.solvers.base import Family, RunStatus, SolverResult
from benchzero.stats.analysis import run_statistical_analysis
from benchzero.metrics.compute import aggregate_by_instance_solver, compute_metrics_table, RunSummary


@pytest.fixture
def minimal_cfg() -> ExperimentConfig:
    return ExperimentConfig(
        schema_version=2,
        n_obj=4,
        lambda_penalty=1.0,
        feas_tol=1e-9,
        meta_population=10,
        meta_max_evaluations=50,
        meta_budget_seconds=600,
        exact_budget_seconds=3600,
        exact_on_large=False,
        stochastic_seeds=[1],
        sbx_pc=0.9,
        sbx_eta=15,
        pm_eta=20,
        das_dennis_partitions=6,
        ref_dirs_method="energy",
        ref_dirs_seed=1,
        moead_population=100,
        moead_neighbours=15,
        moead_prob_neighbor_mating=0.9,
        moead_nr=2,
        saga_T0=0.1,
        saga_alpha=0.95,
        eps_grid_size=7,
        eps_delta=1e-3,
        payoff_fraction=0.1,
        mip_rel_gap=1e-6,
        cp_workers=1,
        cp_random_seed=42,
        quant_time_scale=100,
        quant_cost_scale=100,
        quant_skill_scale=100,
        hv_ref_offset=1.1,
        friedman_alpha=0.05,
        physical_cores=None,
        parallel_workers=1,
        job_order_seed=42,
    )


@pytest.fixture
def synthetic_benchmark_run(minimal_cfg: ExperimentConfig):
    """Create a complete synthetic benchmark run directory with raw runs, metrics, and stats."""
    rng = np.random.default_rng(123)
    instances = []
    for idx, i_id in enumerate(["S1", "S2", "M1"]):
        n, m, K = 10 + idx * 10, 3 + idx, 5
        inst = WAPInstance(
            id=i_id, n=n, m=m, K=K, seed=42 + idx,
            cost=rng.uniform(10, 50, n),
            capacity=rng.uniform(5, 20, n),
            skills=rng.uniform(0, 1, (n, K)),
            availability=np.ones((n, m), dtype=bool),
            demand=rng.uniform(0, 1, (m, K)),
            duration=rng.uniform(2, 10, m),
            staffing=np.ones(m, dtype=int),
        )
        instances.append(inst)

    solvers = ["greedy_cost", "list_balance", "nsga2", "nsga3"]

    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir) / "test_run"
        run_dir.mkdir(parents=True)

        # Write dummy raw runs and index
        index_rows = []
        for inst in instances:
            for s_key in solvers:
                fam = Family.HEURISTIC if "greedy" in s_key or "list" in s_key else Family.METAHEURISTIC
                seed = 1 if fam == Family.METAHEURISTIC else None
                seed_str = str(seed) if seed is not None else "NA"
                run_id = f"{inst.id}__{s_key}__s{seed_str}"
                res = SolverResult(
                    instance_id=inst.id,
                    solver=s_key,
                    family=fam,
                    seed=seed,
                    X=[np.ones((inst.n, inst.m), dtype=bool)],
                    F=np.array([[100.0, 5.0, 0.0, 0.0]]),
                    feasible=np.array([True]),
                    status=RunStatus.COMPLETED,
                    runtime_wall_s=0.5,
                    runtime_cpu_s=0.5,
                    evaluations=100 if fam == Family.METAHEURISTIC else None,
                    termination_reason="done",
                    metadata={},
                )
                save_run(run_dir, res, inst)
                index_rows.append({
                    "run_id": run_id,
                    "instance_id": inst.id,
                    "regime": inst.regime,
                    "solver": s_key,
                    "family": fam.value,
                    "seed": seed_str,
                    "status": RunStatus.COMPLETED.value,
                    "termination_reason": "done",
                    "n_solutions": 1,
                    "n_feasible": 1,
                    "feasibility_rate": 1.0,
                    "evaluations": 100 if fam == Family.METAHEURISTIC else "",
                    "runtime_wall_s": 0.5,
                    "runtime_cpu_s": 0.5,
                    "model": "",
                })

        pd.DataFrame(index_rows).to_csv(run_dir / "runs_index.csv", index=False)

        # Compute metrics
        summaries = [
            RunSummary(
                instance_id=inst.id,
                solver=s_key,
                family="heuristic" if "greedy" in s_key or "list" in s_key else "metaheuristic",
                seed=1 if "nsga" in s_key else None,
                status="COMPLETED",
                F4=np.array([[100.0, 5.0, 0.0, 0.0]]),
                n_solutions=1,
                n_feasible=1,
                runtime_wall_s=0.5,
                runtime_cpu_s=0.5,
                evaluations=100 if "nsga" in s_key else None,
                regime=inst.regime,
                n=inst.n,
                m=inst.m,
            )
            for inst in instances
            for s_key in solvers
        ]
        metrics_df = compute_metrics_table(summaries, minimal_cfg)
        metrics_df.to_csv(run_dir / "metrics.csv", index=False)

        agg_df = aggregate_by_instance_solver(metrics_df)
        agg_df.to_csv(run_dir / "metrics_by_instance_solver.csv", index=False)

        # Run stats
        run_statistical_analysis(
            run_dir=run_dir,
            cfg=minimal_cfg,
            instances=instances,
            summaries=summaries,
            agg_df=agg_df,
            metrics_df=metrics_df,
            is_smoke=True,
        )

        # Manifest and integrity
        manifest = {
            "schema_version": "1.0",
            "run_name": "test_run",
            "profile": "smoke",
        }
        write_manifest(run_dir, manifest)
        write_integrity_json(run_dir)

        yield run_dir, minimal_cfg, instances


class TestReporting:
    """AC-P13-1, AC-P13-2, IN-09, IN-11."""

    def test_in09_report_fails_on_corrupt_raw_file(self, synthetic_benchmark_run):
        """IN-09: report fails with ReportError naming the file when a raw file is corrupted."""
        run_dir, cfg, instances = synthetic_benchmark_run

        # Find a .npz file and corrupt it
        npz_files = list(run_dir.rglob("*.npz"))
        assert len(npz_files) > 0
        target_npz = npz_files[0]

        # Overwrite with garbage bytes
        target_npz.write_bytes(b"CORRUPTED_GARBAGE_BYTES")

        # build_report must raise ReportError naming target_npz
        with pytest.raises(ReportError) as exc_info:
            build_report(run_dir=run_dir, is_smoke=True)

        assert target_npz.name in str(exc_info.value) or str(target_npz) in str(exc_info.value)

    def test_ac_p13_1_and_2_smoke_report_artefacts(self, synthetic_benchmark_run):
        """AC-P13-1 and AC-P13-2: Smoke run generates all tables/figures, no paper_tables/."""
        run_dir, cfg, instances = synthetic_benchmark_run

        res = build_report(run_dir=run_dir, is_smoke=True)
        assert res["is_smoke"] is True

        report_dir = run_dir / "report"
        assert report_dir.exists()

        # Check tables
        tables_dir = report_dir / "tables"
        assert (tables_dir / "table2_solvers.csv").exists()
        assert (tables_dir / "table2_solvers.md").exists()
        assert (tables_dir / "table3_metrics.csv").exists()
        assert (tables_dir / "table3_metrics.md").exists()
        assert (tables_dir / "table4_ranks.csv").exists()
        assert (tables_dir / "table4_ranks.md").exists()
        assert (tables_dir / "table_nemenyi_pairwise.csv").exists()
        assert (tables_dir / "table_sensitivity.csv").exists()

        # Check figures
        figures_dir = report_dir / "figures"
        assert (figures_dir / "figure2_runtime_vs_n.png").exists()
        assert (figures_dir / "figure2_runtime_vs_n.pdf").exists()
        assert (figures_dir / "figure3_hv_vs_runtime.png").exists()
        assert (figures_dir / "figure3_hv_vs_runtime.pdf").exists()
        assert (figures_dir / "figure4_front_projections.png").exists()
        assert (figures_dir / "figure4_front_projections.pdf").exists()
        assert (figures_dir / "figure5_cd_diagram.png").exists()
        assert (figures_dir / "figure5_cd_diagram.pdf").exists()

        # Check documentation
        assert (report_dir / "README_numbers.md").exists()
        assert (report_dir / "report.md").exists()

        # Smoke stamp check (AC-P13-2)
        md_text = (tables_dir / "table2_solvers.md").read_text(encoding="utf-8")
        assert "SMOKE RUN — NOT FOR PUBLICATION" in md_text

        # paper_tables/ MUST NOT exist for smoke runs (AC-P13-2)
        assert not (run_dir / "paper_tables").exists()

    def test_official_report_creates_paper_tables(self, synthetic_benchmark_run):
        """Official report (is_smoke=False) creates paper_tables/ with LaTeX files."""
        run_dir, cfg, instances = synthetic_benchmark_run

        res = build_report(run_dir=run_dir, is_smoke=False)
        assert res["is_smoke"] is False

        paper_tables_dir = run_dir / "paper_tables"
        assert paper_tables_dir.exists()
        assert (paper_tables_dir / "table2_solvers.tex").exists()
        assert (paper_tables_dir / "table3_metrics.tex").exists()
        assert (paper_tables_dir / "table4_ranks.tex").exists()

        # Check LaTeX syntax basics
        t2_tex = (paper_tables_dir / "table2_solvers.tex").read_text(encoding="utf-8")
        assert "\\begin{table" in t2_tex
        assert "\\toprule" in t2_tex
        assert "\\bottomrule" in t2_tex
        assert "ε" not in t2_tex
        assert "MIQCP + $\\epsilon$-constraint" in t2_tex

        t3_tex = (paper_tables_dir / "table3_metrics.tex").read_text(encoding="utf-8")
        assert "CPU (s)" in t3_tex
        assert "Wall (s)" in t3_tex
        assert "ε" not in t3_tex

        # Check Table 2 greedy mechanism & Figures display name
        t2_md = (run_dir / "report" / "tables" / "table2_solvers.md").read_text(encoding="utf-8")
        assert "least-loaded tie breaking" not in t2_md
        from benchzero.reporting.figures import SOLVER_DISPLAY
        assert SOLVER_DISPLAY["milp_eps"] == "MIQCP + ε-constraint"

    def test_in11_verify_passes_and_fails_on_tampered_file(self, synthetic_benchmark_run):
        """IN-11: verify passes on untouched run and fails on altered file."""
        run_dir, cfg, instances = synthetic_benchmark_run

        # 1. Untouched verification must succeed
        success, msg = verify_run(run_dir=run_dir, cfg=cfg, instances=instances)
        assert success is True, f"Verification failed unexpectedly: {msg}"

        # 2. Tamper with metrics.csv
        metrics_csv = run_dir / "metrics.csv"
        content = metrics_csv.read_text(encoding="utf-8")
        metrics_csv.write_text(content + "\n999,tampered\n", encoding="utf-8")

        # Verification must now fail
        success, msg = verify_run(run_dir=run_dir, cfg=cfg, instances=instances)
        assert success is False
        assert "mismatch" in msg.lower() or "integrity" in msg.lower()

    def test_cli_report_and_verify_subcommands(self, synthetic_benchmark_run):
        """Test invoking report and verify via the CLI."""
        from benchzero.cli import main

        run_dir, cfg, instances = synthetic_benchmark_run

        # Run report via CLI
        ret_rep = main(["report", "--run-dir", str(run_dir), "--smoke"])
        assert ret_rep == 0

        # Run verify via CLI
        ret_ver = main(["verify", "--run-dir", str(run_dir)])
        assert ret_ver == 0
