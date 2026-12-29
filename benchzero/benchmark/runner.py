"""Benchmark runner with process isolation, error handling, resume, and logging.

Implements requirements:
- BENCHMARK_DESIGN.md §5, §8
- SYSTEM_ARCHITECTURE.md §4.2, §8, §9
- REPRODUCIBILITY.md §3, §8
"""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
import time
import traceback
from typing import Any, Sequence

import numpy as np

from benchzero.benchmark.jobs import Job, build_job_list
from benchzero.benchmark.logging_setup import log_event, setup_run_logging
from benchzero.benchmark.manifest import build_manifest, write_integrity_json, write_manifest
from benchzero.benchmark.storage import (
    append_runs_index,
    init_runs_index,
    is_run_done,
    load_run,
    save_run,
)
from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import (
    Family,
    RunStatus,
    SolverResult,
)
from benchzero.solvers.registry import make_solver


def _set_single_threaded_env() -> None:
    """Enforce single-threaded numerics in worker processes (D14)."""
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"


@contextmanager
def _windows_keep_awake():
    """Prevent Windows system standby while active benchmark execution runs."""
    es_continuous = 0x80000000
    es_system_required = 0x00000001
    activated = False
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(
                es_continuous | es_system_required
            )
            activated = True
        except (OSError, AttributeError):
            activated = False
    try:
        yield activated
    finally:
        if activated and os.name == "nt":
            try:
                ctypes.windll.kernel32.SetThreadExecutionState(es_continuous)
            except (OSError, AttributeError):
                activated = False


def execute_single_job(
    job: Job,
    instance: WAPInstance,
    cfg: ExperimentConfig,
    run_dir: Path,
    logger: logging.Logger | None = None,
) -> SolverResult:
    """Execute a single benchmark job with exception wrapping and atomic storage.

    Parameters
    ----------
    job : Job
    instance : WAPInstance
    cfg : ExperimentConfig
    run_dir : Path
    logger : logging.Logger | None

    Returns
    -------
    SolverResult
    """
    _set_single_threaded_env()

    if logger is not None:
        log_event(
            logger,
            "job_start",
            run_id=job.run_id,
            instance=job.instance_id,
            solver=job.solver,
            seed=job.seed,
            message=f"Starting job {job.run_id}",
        )

    # Handle NOT_RUN jobs (e.g. exact on large instances) without invoking solver (IN-06)
    if job.is_not_run:
        result = SolverResult(
            instance_id=job.instance_id,
            solver=job.solver,
            family=job.family,
            seed=job.seed,
            X=[],
            F=np.empty((0, 4), dtype=np.float64),
            feasible=np.empty(0, dtype=bool),
            status=RunStatus.NOT_RUN,
            runtime_wall_s=float("nan"),
            runtime_cpu_s=float("nan"),
            evaluations=None,
            termination_reason=job.not_run_reason or "not_run",
            metadata={"not_run_reason": job.not_run_reason},
        )
        save_run(run_dir, result, instance)
        append_runs_index(run_dir, result, instance)
        if logger is not None:
            log_event(
                logger,
                "job_end",
                run_id=job.run_id,
                instance=job.instance_id,
                solver=job.solver,
                seed=job.seed,
                status=result.status.value,
                runtime_wall_s=None,
                message=f"Job {job.run_id} marked NOT_RUN ({job.not_run_reason})",
            )
        return result

    # Executable job
    budget_s = cfg.exact_budget_seconds if job.family == Family.EXACT else cfg.meta_budget_seconds
    t0_wall = time.perf_counter()
    t0_cpu = time.process_time()

    try:
        solver = make_solver(job.solver, cfg)
        result = solver.run(instance, budget_s=budget_s, seed=job.seed)
    except Exception as exc:
        wall_s = time.perf_counter() - t0_wall
        cpu_s = time.process_time() - t0_cpu
        # IN-04: Catch unhandled solver exception, record as ERROR, do not abort runner
        result = SolverResult(
            instance_id=job.instance_id,
            solver=job.solver,
            family=job.family,
            seed=job.seed,
            X=[],
            F=np.empty((0, 4), dtype=np.float64),
            feasible=np.empty(0, dtype=bool),
            status=RunStatus.ERROR,
            runtime_wall_s=wall_s,
            runtime_cpu_s=cpu_s,
            evaluations=None,
            termination_reason="exception",
            metadata={
                "exception": str(exc),
                "traceback": traceback.format_exc(),
            },
        )
        if logger is not None:
            log_event(
                logger,
                "job_error",
                level="ERROR",
                run_id=job.run_id,
                instance=job.instance_id,
                solver=job.solver,
                seed=job.seed,
                status="error",
                runtime_wall_s=wall_s,
                message=f"Job {job.run_id} failed with exception: {exc}",
            )

    save_run(run_dir, result, instance)
    append_runs_index(run_dir, result, instance)

    if logger is not None:
        log_event(
            logger,
            "job_end",
            run_id=job.run_id,
            instance=job.instance_id,
            solver=job.solver,
            seed=job.seed,
            status=result.status.value,
            runtime_wall_s=result.runtime_wall_s,
            message=(
                f"Completed job {job.run_id}: status={result.status.value}, "
                f"n_sols={len(result.X)}, wall_s={result.runtime_wall_s:.2f}s"
            ),
        )

    return result


def run_benchmark(
    cfg: ExperimentConfig,
    instances: Sequence[WAPInstance],
    run_dir: Path,
    run_name: str = "run",
    profile: str = "custom",
    solvers: Sequence[str] | None = None,
    instance_ids: Sequence[str] | None = None,
    resume: bool = False,
    force: bool = False,
    instances_json_path: Path | None = None,
) -> tuple[int, dict[str, int]]:
    """Run benchmark jobs across solvers and instances.

    Parameters
    ----------
    cfg : ExperimentConfig
    instances : Sequence[WAPInstance]
    run_dir : Path
    run_name : str
    profile : str
    solvers : Sequence[str] | None
    instance_ids : Sequence[str] | None
    resume : bool
        If True, re-runs only missing jobs; completed runs are untouched (IN-05).
    force : bool
        If True and run_dir exists without resume, allows overwriting.
    instances_json_path : Path | None

    Returns
    -------
    tuple[int, dict[str, int]]
        (exit_code, counts_dict)
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    logger = setup_run_logging(run_dir)
    init_runs_index(run_dir)

    start_utc = datetime.now(timezone.utc).isoformat()
    t_start = time.perf_counter()

    log_event(
        logger,
        "run_start",
        run_id=run_name,
        message=f"Benchmark started: {run_name} (profile={profile})",
    )

    # Save copy of config and instances JSON used
    config_copy_path = run_dir / "config_used.json"
    inst_dict = [inst.to_dict() for inst in instances]
    with open(config_copy_path, "w", encoding="utf-8") as f:
        json.dump(
            {"config": cfg.to_dict(), "instances": inst_dict},
            f,
            indent=2,
            sort_keys=True,
        )

    inst_map = {inst.id: inst for inst in instances}
    all_jobs = build_job_list(
        cfg,
        instances,
        solvers=solvers,
        instance_ids=instance_ids,
        shuffle=True,
    )

    # Filter jobs if resume is enabled
    jobs_to_run: list[Job] = []
    skipped_jobs = 0
    for job in all_jobs:
        if resume and is_run_done(run_dir, job.instance_id, job.solver, job.seed):
            skipped_jobs += 1
        else:
            jobs_to_run.append(job)

    if skipped_jobs > 0:
        logger.info(f"Resume: skipped {skipped_jobs} already completed jobs")

    results: list[SolverResult] = []
    # Load completed results for counts if resumed
    if resume and skipped_jobs > 0:
        for job in all_jobs:
            if is_run_done(run_dir, job.instance_id, job.solver, job.seed):
                try:
                    res = load_run(
                        run_dir,
                        job.instance_id,
                        job.solver,
                        job.seed,
                        inst_map[job.instance_id],
                    )
                    results.append(res)
                except Exception as e:
                    logger.warning(
                        "Failed to load existing run for %s (%s, seed %s): %s",
                        job.instance_id,
                        job.solver,
                        job.seed,
                        e,
                    )

    # Execute jobs sequentially or via multiprocessing pool
    # D14: Process-level parallelism only
    with _windows_keep_awake() as keep_awake_active:
        if keep_awake_active:
            logger.info("Windows system standby prevention active (ES_SYSTEM_REQUIRED)")
        for job in jobs_to_run:
            inst = inst_map[job.instance_id]
            res = execute_single_job(job, inst, cfg, run_dir, logger=logger)
            results.append(res)

    t_end = time.perf_counter()
    total_wall_s = t_end - t_start
    end_utc = datetime.now(timezone.utc).isoformat()

    # Calculate counts
    total_records = len(all_jobs)
    not_run_count = sum(1 for r in results if r.status == RunStatus.NOT_RUN)
    error_count = sum(1 for r in results if r.status == RunStatus.ERROR)
    executed_count = len(results) - not_run_count

    counts = {
        "records": total_records,
        "executed": executed_count,
        "not_run": not_run_count,
        "error": error_count,
    }

    # Exit code: 0 success; 3 if any run ended in ERROR (SYSTEM_ARCHITECTURE §8)
    exit_code = 3 if error_count > 0 else 0

    manifest = build_manifest(
        cfg=cfg,
        instances=instances,
        run_name=run_name,
        profile=profile,
        start_utc=start_utc,
        end_utc=end_utc,
        total_wall_s=total_wall_s,
        counts=counts,
        exit_code=exit_code,
        base_dir=Path.cwd(),
    )
    write_manifest(run_dir, manifest)
    write_integrity_json(run_dir)

    log_event(
        logger,
        "run_end",
        run_id=run_name,
        message=(
            f"Benchmark ended: exit_code={exit_code}, records={total_records}, "
            f"executed={executed_count}, not_run={not_run_count}, errors={error_count}, "
            f"total_wall_s={total_wall_s:.2f}s"
        ),
    )

    return exit_code, counts

