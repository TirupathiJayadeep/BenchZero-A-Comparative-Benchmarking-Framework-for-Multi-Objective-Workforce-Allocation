"""Command-line interface for BenchZero.

See SYSTEM_ARCHITECTURE.md §8 and REPRODUCIBILITY.md §5.
Commands:
- generate: generate instances, print summary and verify fingerprints.
- run: execute benchmark experiments, supports --smoke, --resume, --dry-run.
- metrics: compute Pareto quality indicators and write metrics.csv.
- stats: run statistical analysis (Friedman + Nemenyi + sensitivity).
- report: generate benchmark tables, figures, and summary documentation.
- verify: check cryptographic integrity and reproducibility (exit code 4 on mismatch).
- all: run full benchmarking, metrics, stats, report, and verify pipeline.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path
import sys
from typing import Sequence

import pandas as pd

from benchzero.benchmark.jobs import build_job_list, get_solver_family
from benchzero.benchmark.manifest import write_integrity_json
from benchzero.benchmark.runner import run_benchmark
from benchzero.benchmark.storage import load_summaries
from benchzero.config import ExperimentConfig, load_config
from benchzero.instance.fingerprint import instance_fingerprint
from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.metrics.compute import aggregate_by_instance_solver, compute_metrics_table
from benchzero.solvers.base import Family
from benchzero.solvers.registry import SOLVER_KEYS


def _load_instances(instances_path: Path) -> list[WAPInstance]:
    """Load and generate all WAPInstance objects from JSON definition."""
    if not instances_path.exists():
        raise FileNotFoundError(f"Instances file not found: {instances_path}")

    with open(instances_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    inst_list: list[dict] = data["instances"] if "instances" in data else data
    return [generate_instance(item) for item in inst_list]


def cmd_generate(args: argparse.Namespace) -> int:
    """Generate instances and verify SHA-256 fingerprints against golden reference."""
    inst_path = Path(args.instances)
    instances = _load_instances(inst_path)

    golden_path = inst_path.parent / "golden_fingerprints.json"
    golden_fps: dict[str, str] = {}
    if golden_path.exists():
        with open(golden_path, "r", encoding="utf-8") as f:
            golden_fps = json.load(f)

    print(f"\n{'ID':<6} {'Regime':<8} {'n':<5} {'m':<5} {'K':<4} {'Fingerprint (SHA-256)':<64} {'Golden Match'}")
    print("-" * 98)

    all_matched = True
    for inst in instances:
        fp = instance_fingerprint(inst)
        matched = "OK"
        if golden_fps:
            expected = golden_fps.get(inst.id)
            if expected != fp:
                matched = "MISMATCH"
                all_matched = False
        print(f"{inst.id:<6} {inst.regime:<8} {inst.n:<5} {inst.m:<5} {inst.K:<4} {fp:<64} {matched}")

    print("-" * 98)
    print(f"Total instances generated: {len(instances)}\n")

    if not all_matched:
        print("ERROR: One or more fingerprints did not match golden_fingerprints.json!", file=sys.stderr)
        return 2

    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Execute benchmark run or print dry-run job table."""
    cfg_path = Path(args.config)
    cfg = load_config(cfg_path)

    # Smoke profile override (reads configs/experiment.json["profiles"]["smoke"])
    profile = "official"
    smoke_profile = cfg.profiles.get("smoke", {}) if args.smoke else {}
    if args.smoke:
        profile = "smoke"
        cfg = dataclasses.replace(
            cfg,
            meta_population=int(smoke_profile.get("meta_population", 10)),
            meta_max_evaluations=int(smoke_profile.get("meta_max_evaluations", 2000)),
            meta_budget_seconds=float(smoke_profile.get("meta_budget_seconds", 30.0)),
            exact_budget_seconds=float(smoke_profile.get("exact_budget_seconds", 60.0)),
            stochastic_seeds=list(smoke_profile.get("stochastic_seeds", [1])),
            eps_grid_size=int(smoke_profile.get("eps_grid_size", 3)),
            parallel_workers=int(smoke_profile.get("parallel_workers", 1)),
        )

    inst_path = Path(args.instances)
    instances = _load_instances(inst_path)

    solvers = [s.strip() for s in args.solvers.split(",")] if args.solvers else None
    if args.smoke and not args.instance_ids:
        instance_ids = list(smoke_profile.get("instance_ids", ["S1", "S2", "M1"]))
    else:
        instance_ids = [i.strip() for i in args.instance_ids.split(",")] if args.instance_ids else None

    # Handle --dry-run
    if args.dry_run:
        jobs = build_job_list(
            cfg,
            instances,
            solvers=solvers,
            instance_ids=instance_ids,
            shuffle=False,
        )

        n_total = len(jobs)
        n_not_run = sum(1 for j in jobs if j.is_not_run)
        n_exec = n_total - n_not_run

        print(f"\nBenchZero Benchmark Dry-Run Table (Profile: {profile})")
        print("=" * 70)
        print(f"{'Solver':<15} {'Family':<15} {'Executable':<12} {'NOT_RUN':<10} {'Total Records'}")
        print("-" * 70)

        # Per-solver summary
        active_solvers = sorted(list({j.solver for j in jobs}))
        for s_key in active_solvers:
            s_jobs = [j for j in jobs if j.solver == s_key]
            fam = get_solver_family(s_key).value
            s_exec = sum(1 for j in s_jobs if not j.is_not_run)
            s_not_run = sum(1 for j in s_jobs if j.is_not_run)
            print(f"{s_key:<15} {fam:<15} {s_exec:<12} {s_not_run:<10} {len(s_jobs)}")

        print("-" * 70)
        print(f"{'TOTAL':<15} {'':<15} {n_exec:<12} {n_not_run:<10} {n_total}")
        print("=" * 70)
        print(f"Summary: {n_total} records total ({n_exec} executable + {n_not_run} NOT_RUN).\n")
        return 0

    run_dir = Path(args.out)
    if run_dir.exists() and not args.resume and not args.force:
        print(
            f"ERROR: Run directory '{run_dir}' already exists. Use --resume to continue or --force to overwrite.",
            file=sys.stderr,
        )
        return 2

    exit_code, counts = run_benchmark(
        cfg=cfg,
        instances=instances,
        run_dir=run_dir,
        run_name=run_dir.name,
        profile=profile,
        solvers=solvers,
        instance_ids=instance_ids,
        resume=args.resume,
        force=args.force,
        instances_json_path=inst_path,
    )
    return exit_code


def cmd_metrics(args: argparse.Namespace) -> int:
    """Compute Pareto quality indicators from stored runs and write metrics.csv."""
    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"ERROR: Run directory '{run_dir}' does not exist.", file=sys.stderr)
        return 2

    cfg_path = Path(args.config)
    cfg = load_config(cfg_path)

    inst_path = Path(args.instances)
    instances = _load_instances(inst_path)

    summaries = load_summaries(run_dir, instances)
    if not summaries:
        print(f"ERROR: No run summaries loaded from '{run_dir}'.", file=sys.stderr)
        return 2

    metrics_df = compute_metrics_table(summaries, cfg)
    metrics_path = run_dir / "metrics.csv"
    metrics_df.to_csv(metrics_path, index=False)
    print(f"Saved: {metrics_path} ({len(metrics_df)} rows)")

    agg_df = aggregate_by_instance_solver(metrics_df)
    agg_path = run_dir / "metrics_by_instance_solver.csv"
    agg_df.to_csv(agg_path, index=False)
    print(f"Saved: {agg_path} ({len(agg_df)} rows)")

    write_integrity_json(run_dir)
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Run statistical analysis on computed metrics."""
    from benchzero.stats.analysis import run_statistical_analysis

    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"ERROR: Run directory '{run_dir}' does not exist.", file=sys.stderr)
        return 2

    cfg_path = Path(args.config)
    cfg = load_config(cfg_path)

    inst_path = Path(args.instances)
    instances = _load_instances(inst_path)

    is_smoke = args.smoke if hasattr(args, "smoke") else False

    try:
        summary = run_statistical_analysis(
            run_dir=run_dir,
            cfg=cfg,
            instances=instances,
            is_smoke=is_smoke,
        )
        print(f"Friedman significant: {summary['friedman_significant']}")
        if summary["post_hoc_interpretable"]:
            print(f"Nemenyi CD: {summary['nemenyi_CD']:.3f}")
        return 0
    except Exception as e:
        print(f"ERROR during statistical analysis: {e}", file=sys.stderr)
        return 1


def cmd_report(args: argparse.Namespace) -> int:
    """Generate benchmark tables, figures, and summary report."""
    from benchzero.reporting.report import build_report

    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"ERROR: Run directory '{run_dir}' does not exist.", file=sys.stderr)
        return 2

    is_smoke = args.smoke if hasattr(args, "smoke") else False

    try:
        build_report(run_dir=run_dir, is_smoke=is_smoke)
        return 0
    except Exception as e:
        print(f"ERROR during report generation: {e}", file=sys.stderr)
        return 1


def cmd_verify(args: argparse.Namespace) -> int:
    """Verify cryptographic integrity and reproducibility of stored run outputs."""
    from benchzero.reporting.verify import verify_run

    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"ERROR: Run directory '{run_dir}' does not exist.", file=sys.stderr)
        return 2

    cfg_path = Path(args.config) if hasattr(args, "config") and args.config else None
    cfg = load_config(cfg_path) if cfg_path and cfg_path.exists() else None

    inst_path = Path(args.instances) if hasattr(args, "instances") and args.instances else None
    instances = _load_instances(inst_path) if inst_path and inst_path.exists() else None

    success, msg = verify_run(
        run_dir=run_dir,
        cfg=cfg,
        instances=instances,
        instances_path=inst_path,
    )

    if success:
        print(f"VERIFICATION SUCCESS: {msg}")
        return 0
    else:
        print(f"VERIFICATION FAILURE: {msg}", file=sys.stderr)
        return 4


def cmd_all(args: argparse.Namespace) -> int:
    """Execute run followed by metrics, stats, report, and verify."""
    ret_run = cmd_run(args)
    if ret_run not in (0, 3):
        return ret_run

    args.run_dir = args.out
    ret_metrics = cmd_metrics(args)
    if ret_metrics != 0:
        return ret_metrics

    ret_stats = cmd_stats(args)
    if ret_stats != 0:
        return ret_stats

    ret_report = cmd_report(args)
    if ret_report != 0:
        return ret_report

    ret_verify = cmd_verify(args)
    if ret_verify != 0:
        return ret_verify

    return ret_run


def main(argv: Sequence[str] | None = None) -> int:
    """BenchZero CLI entry point."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "paretobench":
        from benchzero.pareto_run import main as pareto_main

        return pareto_main(args[1:])
    parser = argparse.ArgumentParser(
        prog="benchzero",
        description="BenchZero: Multi-Objective Workforce Allocation Benchmarking Framework",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("paretobench", help="Run the ParetoBench-WA three-objective study")

    # 1. generate
    p_gen = subparsers.add_parser("generate", help="Generate instances and check fingerprints")
    p_gen.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_gen.set_defaults(func=cmd_generate)

    # 2. run
    p_run = subparsers.add_parser("run", help="Execute benchmark experiments")
    p_run.add_argument("--config", default="configs/experiment.json", help="Path to experiment config JSON")
    p_run.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_run.add_argument("--solvers", help="Comma-separated solver keys")
    p_run.add_argument("--instance-ids", help="Comma-separated instance IDs")
    p_run.add_argument("--out", default="results/official_run", help="Output directory")
    p_run.add_argument("--smoke", action="store_true", help="Run in fast smoke mode")
    p_run.add_argument("--resume", action="store_true", help="Resume an existing run")
    p_run.add_argument("--force", action="store_true", help="Overwrite existing output directory")
    p_run.add_argument("--dry-run", action="store_true", help="Print job execution table without running")
    p_run.set_defaults(func=cmd_run)

    # 3. metrics
    p_met = subparsers.add_parser("metrics", help="Compute metrics from completed runs")
    p_met.add_argument("--run-dir", default="results/official_run", help="Benchmark run directory")
    p_met.add_argument("--config", default="configs/experiment.json", help="Path to experiment config JSON")
    p_met.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_met.set_defaults(func=cmd_metrics)

    # 4. stats
    p_stats = subparsers.add_parser("stats", help="Run statistical analysis (Friedman + Nemenyi)")
    p_stats.add_argument("--run-dir", default="results/official_run", help="Benchmark run directory")
    p_stats.add_argument("--config", default="configs/experiment.json", help="Path to experiment config JSON")
    p_stats.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_stats.add_argument("--smoke", action="store_true", help="Mark as smoke run")
    p_stats.set_defaults(func=cmd_stats)

    # 5. report
    p_rep = subparsers.add_parser("report", help="Generate benchmark tables and figures")
    p_rep.add_argument("--run-dir", default="results/official_run", help="Benchmark run directory")
    p_rep.add_argument("--smoke", action="store_true", help="Mark as smoke run (no paper_tables/)")
    p_rep.set_defaults(func=cmd_report)

    # 6. verify
    p_ver = subparsers.add_parser("verify", help="Verify run integrity and reproducibility (exit 4 on failure)")
    p_ver.add_argument("--run-dir", default="results/official_run", help="Benchmark run directory")
    p_ver.add_argument("--config", default="configs/experiment.json", help="Path to experiment config JSON")
    p_ver.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_ver.set_defaults(func=cmd_verify)

    # 7. all
    p_all = subparsers.add_parser("all", help="Execute run followed by metrics")
    p_all.add_argument("--config", default="configs/experiment.json", help="Path to experiment config JSON")
    p_all.add_argument("--instances", default="configs/instances.json", help="Path to instances JSON")
    p_all.add_argument("--solvers", help="Comma-separated solver keys")
    p_all.add_argument("--instance-ids", help="Comma-separated instance IDs")
    p_all.add_argument("--out", default="results/smoke_run", help="Output directory")
    p_all.add_argument("--smoke", action="store_true", help="Run in fast smoke mode")
    p_all.add_argument("--resume", action="store_true", help="Resume an existing run")
    p_all.add_argument("--force", action="store_true", help="Overwrite existing output directory")
    p_all.add_argument("--dry-run", action="store_true", help="Print job execution table without running")
    p_all.set_defaults(func=cmd_all)

    parsed = parser.parse_args(argv)
    return parsed.func(parsed)


if __name__ == "__main__":
    sys.exit(main())
