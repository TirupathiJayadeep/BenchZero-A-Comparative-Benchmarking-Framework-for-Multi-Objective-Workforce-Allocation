"""Integration tests for benchmark runner, storage, manifest, and CLI.

Test IDs: IN-02, IN-03, IN-04, IN-05, IN-06, IN-07, IN-08, IN-10.
See TESTING_STRATEGY.md §4.9 and ACCEPTANCE_CRITERIA.md AC-P11-1.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
import time
from unittest.mock import patch

import numpy as np
import pytest

from benchzero.benchmark.jobs import Job, build_job_list
from benchzero.benchmark.manifest import build_manifest, write_manifest
from benchzero.benchmark.runner import execute_single_job, run_benchmark
from benchzero.benchmark.storage import (
    _atomic_write_file,
    get_run_paths,
    is_run_done,
    load_run,
    load_summaries,
    save_run,
)
from benchzero.config import load_config
from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.metrics.compute import compute_metrics_table
from benchzero.solvers.base import Family, RunStatus, SolverResult


@pytest.fixture
def sample_instances() -> list[WAPInstance]:
    """Load S1 and L1 instances for testing."""
    with open("configs/instances.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    items = data["instances"]
    s1_def = next(d for d in items if d["id"] == "S1")
    l1_def = next(d for d in items if d["id"] == "L1")
    return [generate_instance(s1_def), generate_instance(l1_def)]


def test_in02_storage_roundtrip(tmp_path: Path, t0_instance: WAPInstance):
    """IN-02: Storage round trip reproduces X, F, feasible bit-exact, and equal JSON fields."""
    X_sample = [
        np.array([[1, 1], [1, 0], [0, 0]], dtype=bool),
        np.array([[1, 0], [0, 1], [1, 0]], dtype=bool),
    ]
    F_sample = np.array([[140.0, 2.494438, 0.4, 0.0], [200.0, 0.942809, 0.3, 0.0]], dtype=np.float64)
    feas_sample = np.array([True, True], dtype=bool)

    res = SolverResult(
        instance_id="T0",
        solver="greedy_cost",
        family=Family.HEURISTIC,
        seed=None,
        X=X_sample,
        F=F_sample,
        feasible=feas_sample,
        status=RunStatus.COMPLETED,
        runtime_wall_s=0.123456,
        runtime_cpu_s=0.098765,
        evaluations=2,
        termination_reason="done",
        model=None,
        points=None,
        metadata={"note": "test_in02"},
    )

    save_run(tmp_path, res, t0_instance)
    loaded = load_run(tmp_path, "T0", "greedy_cost", None, t0_instance)

    # Bit-exact array verification
    assert len(loaded.X) == len(res.X)
    for x_orig, x_load in zip(res.X, loaded.X):
        assert np.array_equal(x_orig, x_load)
    np.testing.assert_array_equal(loaded.F, res.F)
    np.testing.assert_array_equal(loaded.feasible, res.feasible)

    # Scalar and metadata equality
    assert loaded.instance_id == res.instance_id
    assert loaded.solver == res.solver
    assert loaded.family == res.family
    assert loaded.seed == res.seed
    assert loaded.status == res.status
    assert loaded.runtime_wall_s == res.runtime_wall_s
    assert loaded.runtime_cpu_s == res.runtime_cpu_s
    assert loaded.evaluations == res.evaluations
    assert loaded.termination_reason == res.termination_reason
    assert loaded.metadata == res.metadata


def test_in03_atomic_write_crash(tmp_path: Path):
    """IN-03: Simulated crash before atomic replace leaves no partial target file."""
    target_file = tmp_path / "final_target.txt"

    def crashing_write(path: Path):
        path.write_text("partial data", encoding="utf-8")
        raise RuntimeError("Simulated process crash during write")

    with pytest.raises(RuntimeError, match="Simulated process crash"):
        _atomic_write_file(target_file, crashing_write)

    # Target file must not exist
    assert not target_file.exists()
    # No temporary file left over
    leftovers = list(tmp_path.glob("*.tmp_*"))
    assert len(leftovers) == 0


def test_in04_runner_converts_exception_to_error_record(tmp_path: Path, t0_instance: WAPInstance):
    """IN-04: Runner converts an unhandled solver exception into an ERROR record and continues."""
    cfg = load_config()
    job = Job(instance_id="T0", solver="greedy_cost", family=Family.HEURISTIC, seed=None)

    with patch("benchzero.benchmark.runner.make_solver") as mock_make:
        mock_solver = mock_make.return_value
        mock_solver.run.side_effect = RuntimeError("Fatal hardware simulation error")

        res = execute_single_job(job, t0_instance, cfg, tmp_path)

        assert res.status == RunStatus.ERROR
        assert res.termination_reason == "exception"
        assert "Fatal hardware simulation error" in res.metadata["exception"]

        # Run was saved to disk
        loaded = load_run(tmp_path, "T0", "greedy_cost", None, t0_instance)
        assert loaded.status == RunStatus.ERROR


def test_in05_resume_behavior(tmp_path: Path, t0_instance: WAPInstance):
    """IN-05: --resume re-runs only missing jobs; completed runs are untouched (mtime unchanged)."""
    cfg = dataclasses.replace(
        load_config(),
        meta_budget_seconds=1.0,
        exact_budget_seconds=1.0,
    )

    # Run initial benchmark with greedy_cost on T0
    exit_code1, counts1 = run_benchmark(
        cfg=cfg,
        instances=[t0_instance],
        run_dir=tmp_path,
        solvers=["greedy_cost"],
        instance_ids=["T0"],
    )
    assert exit_code1 == 0
    assert counts1["executed"] == 1

    npz_path, json_path = get_run_paths(tmp_path, "T0", "greedy_cost", None)
    assert npz_path.exists()
    mtime_npz_before = npz_path.stat().st_mtime_ns
    mtime_json_before = json_path.stat().st_mtime_ns

    # Small delay to ensure timestamp resolution
    time.sleep(0.05)

    # Re-run with resume=True and an additional solver (list_balance)
    exit_code2, counts2 = run_benchmark(
        cfg=cfg,
        instances=[t0_instance],
        run_dir=tmp_path,
        solvers=["greedy_cost", "list_balance"],
        instance_ids=["T0"],
        resume=True,
    )
    assert exit_code2 == 0
    assert counts2["executed"] == 2

    # Verify initial run files were NOT overwritten
    mtime_npz_after = npz_path.stat().st_mtime_ns
    mtime_json_after = json_path.stat().st_mtime_ns
    assert mtime_npz_before == mtime_npz_after
    assert mtime_json_before == mtime_json_after

    # Verify second solver was executed and saved
    npz_path2, _ = get_run_paths(tmp_path, "T0", "list_balance", None)
    assert npz_path2.exists()


def test_in06_exact_on_large_not_run_spy(tmp_path: Path, sample_instances: list[WAPInstance]):
    """IN-06: NOT_RUN records written for exact solvers on large instances without calling solver."""
    cfg = dataclasses.replace(
        load_config(),
        exact_on_large=False,
        meta_budget_seconds=1.0,
        exact_budget_seconds=1.0,
    )
    l1_instance = next(inst for inst in sample_instances if inst.regime == "large")

    with patch("benchzero.benchmark.runner.make_solver") as mock_make:
        job = Job(
            instance_id=l1_instance.id,
            solver="milp_eps",
            family=Family.EXACT,
            seed=None,
            is_not_run=True,
            not_run_reason="exact_on_large=false",
        )
        res = execute_single_job(job, l1_instance, cfg, tmp_path)

        # Solver must NOT have been instantiated
        mock_make.assert_not_called()

        assert res.status == RunStatus.NOT_RUN
        assert res.termination_reason == "exact_on_large=false"
        assert np.isnan(res.runtime_wall_s)

        # Saved to disk correctly
        loaded = load_run(tmp_path, l1_instance.id, "milp_eps", None, l1_instance)
        assert loaded.status == RunStatus.NOT_RUN


def test_in07_job_order_determinism(sample_instances: list[WAPInstance]):
    """IN-07: Job order is a deterministic function of job_order_seed."""
    cfg1 = dataclasses.replace(load_config(), job_order_seed=12345)
    cfg2 = dataclasses.replace(load_config(), job_order_seed=12345)
    cfg3 = dataclasses.replace(load_config(), job_order_seed=54321)

    jobs1 = build_job_list(cfg1, sample_instances, shuffle=True)
    jobs2 = build_job_list(cfg2, sample_instances, shuffle=True)
    jobs3 = build_job_list(cfg3, sample_instances, shuffle=True)

    ids1 = [j.run_id for j in jobs1]
    ids2 = [j.run_id for j in jobs2]
    ids3 = [j.run_id for j in jobs3]

    assert ids1 == ids2, "Same seed must produce identical job sequence"
    assert ids1 != ids3, "Different seeds should produce different orderings"


def test_in08_metrics_recomputation_determinism(tmp_path: Path, t0_instance: WAPInstance):
    """IN-08: Metrics recomputation from stored runs is deterministic (byte-identical metrics.csv)."""
    cfg = dataclasses.replace(
        load_config(),
        meta_budget_seconds=1.0,
        exact_budget_seconds=1.0,
    )

    # Run heuristics on T0
    run_benchmark(
        cfg=cfg,
        instances=[t0_instance],
        run_dir=tmp_path,
        solvers=["greedy_cost", "list_balance"],
        instance_ids=["T0"],
    )

    summaries = load_summaries(tmp_path, [t0_instance])

    df1 = compute_metrics_table(summaries, cfg)
    df2 = compute_metrics_table(summaries, cfg)

    csv1 = df1.to_csv(index=False)
    csv2 = df2.to_csv(index=False)

    assert csv1 == csv2, "Metrics table CSV recomputation must be byte-identical"


def test_in10_manifest_schema_and_fingerprints(tmp_path: Path, sample_instances: list[WAPInstance]):
    """IN-10: Manifest contains all required fields of REPRODUCIBILITY §3 and fingerprints."""
    cfg = load_config()

    counts = {"records": 10, "executed": 8, "not_run": 2, "error": 0}
    manifest = build_manifest(
        cfg=cfg,
        instances=sample_instances,
        run_name="test_run",
        profile="smoke",
        start_utc="2026-11-19T00:00:00Z",
        end_utc="2026-11-19T00:01:00Z",
        total_wall_s=60.0,
        counts=counts,
        exit_code=0,
        base_dir=Path.cwd(),
    )

    required_fields = [
        "schema_version",
        "blueprint_version",
        "run_name",
        "profile",
        "created_utc",
        "start_utc",
        "end_utc",
        "total_wall_s",
        "git_commit",
        "git_dirty",
        "config_hash",
        "instances_hash",
        "instance_fingerprints",
        "nontrivial_front_diagnostic",
        "python_version",
        "platform",
        "machine",
        "processor",
        "cpu_count_logical",
        "physical_cores",
        "parallel_workers",
        "runtime_comparison_valid",
        "packages",
        "requirements_lock_sha256",
        "env_vars",
        "solver_notes",
        "counts",
        "exit_code",
        "decision_register_sha256",
        "approved_decisions",
    ]

    for field in required_fields:
        assert field in manifest, f"Missing required manifest field: {field}"

    # Verify fingerprints present for all input instances
    for inst in sample_instances:
        assert inst.id in manifest["instance_fingerprints"]
        assert len(manifest["instance_fingerprints"][inst.id]) == 64

    # Verify write_manifest
    m_path = write_manifest(tmp_path, manifest)
    assert m_path.exists()
    loaded = json.loads(m_path.read_text(encoding="utf-8"))
    assert loaded["run_name"] == "test_run"
    assert loaded["packages"]["pyscipopt"] == "6.3.0"
    assert "scip" in loaded["packages"]
    assert "PySCIPOpt" in loaded["solver_notes"]["milp_eps"]
    assert "parallel/maxnthreads=1" in loaded["solver_notes"]["milp_eps"]
    assert loaded["physical_cores"] == 10
    assert loaded["runtime_comparison_valid"] is True
    dec_ids = {d["id"] for d in loaded["approved_decisions"]}
    assert "D1" in dec_ids
    assert "F1 / A4" in dec_ids
    assert "F2" in dec_ids
    assert "F5.A / A2 / A3 (M3 superseded)" in dec_ids
