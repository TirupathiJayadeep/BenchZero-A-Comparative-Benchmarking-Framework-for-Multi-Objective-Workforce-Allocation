"""Atomic storage, loading, and runs indexing for BenchZero results.

Implements raw on-disk format and atomic file replacement per
SYSTEM_ARCHITECTURE.md §9 and BENCHMARK_DESIGN.md §8.
"""

from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np

from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import (
    Family,
    PointStatus,
    RunStatus,
    SolverResult,
)


def _json_default(obj: Any) -> Any:
    """JSON encoder helper for numpy and custom types."""
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        if math.isnan(obj) or math.isinf(obj):
            return str(obj)
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (Family, RunStatus, PointStatus)):
        return obj.value
    elif isinstance(obj, Path):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _atomic_write_file(target_path: Path, write_fn: Any) -> None:
    """Write to a temporary file in the same directory and atomically replace target."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.parent / f"{target_path.stem}.tmp_{os.getpid()}_{np.random.randint(0, 1_000_000)}{target_path.suffix}"
    try:
        write_fn(tmp_path)
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def get_run_paths(run_dir: Path, instance_id: str, solver: str, seed: int | None) -> tuple[Path, Path]:
    """Return (npz_path, json_path) for a run."""
    s_part = f"s{seed}" if seed is not None else "sNA"
    stem = f"{solver}__{s_part}"
    raw_inst_dir = run_dir / "raw" / instance_id
    return raw_inst_dir / f"{stem}.npz", raw_inst_dir / f"{stem}.json"


def is_run_done(run_dir: Path, instance_id: str, solver: str, seed: int | None) -> bool:
    """Return True iff both .npz and .json exist and JSON is valid."""
    npz_path, json_path = get_run_paths(run_dir, instance_id, solver, seed)
    if not (npz_path.exists() and json_path.exists()):
        return False
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            json.load(f)
        return True
    except Exception:
        return False


def save_run(run_dir: Path, result: SolverResult, instance: WAPInstance) -> None:
    """Atomically save SolverResult arrays to .npz and metadata to .json.

    Parameters
    ----------
    run_dir : Path
        Root directory of the benchmark execution (results/<run_name>).
    result : SolverResult
    instance : WAPInstance
    """
    npz_path, json_path = get_run_paths(
        run_dir, result.instance_id, result.solver, result.seed
    )

    # 1. Pack solution matrices X
    N = len(result.X)
    n, m = instance.n, instance.m
    if N > 0:
        X_arr = np.array(result.X, dtype=bool)
        X_flat = X_arr.reshape(N, -1)
        X_packed = np.packbits(X_flat, axis=-1)
        F_arr = np.array(result.F, dtype=np.float64)
        feas_arr = np.array(result.feasible, dtype=bool)
    else:
        ceil_bytes = (n * m + 7) // 8
        X_packed = np.empty((0, ceil_bytes), dtype=np.uint8)
        F_arr = np.empty((0, 4), dtype=np.float64)
        feas_arr = np.empty(0, dtype=bool)

    def write_npz(path: Path) -> None:
        np.savez_compressed(
            path,
            X_packed=X_packed,
            F=F_arr,
            feasible=feas_arr,
        )

    # 2. Serialize scalar fields, points, and metadata to JSON
    meta_dict = {
        "instance_id": result.instance_id,
        "solver": result.solver,
        "family": result.family.value,
        "seed": result.seed,
        "status": result.status.value,
        "runtime_wall_s": result.runtime_wall_s,
        "runtime_cpu_s": result.runtime_cpu_s,
        "evaluations": result.evaluations,
        "termination_reason": result.termination_reason,
        "model": result.model,
        "points": result.points,
        "metadata": result.metadata,
    }

    def write_json(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(meta_dict, f, indent=2, sort_keys=True, default=_json_default)

    # Atomically write both
    _atomic_write_file(npz_path, write_npz)
    _atomic_write_file(json_path, write_json)


def load_run(
    run_dir: Path,
    instance_id: str,
    solver: str,
    seed: int | None,
    instance: WAPInstance,
) -> SolverResult:
    """Load SolverResult from disk, reproducing arrays bit-exactly.

    Parameters
    ----------
    run_dir : Path
    instance_id : str
    solver : str
    seed : int | None
    instance : WAPInstance

    Returns
    -------
    SolverResult
    """
    npz_path, json_path = get_run_paths(run_dir, instance_id, solver, seed)
    if not (npz_path.exists() and json_path.exists()):
        raise FileNotFoundError(f"Missing run files for {instance_id}__{solver}__s{seed}")

    # Load arrays
    with np.load(npz_path) as data:
        X_packed = data["X_packed"]
        F = data["F"]
        feasible = data["feasible"]

    N = X_packed.shape[0]
    n, m = instance.n, instance.m
    if N > 0:
        X_unpacked = (
            np.unpackbits(X_packed, axis=-1)[:, : n * m]
            .reshape(N, n, m)
            .astype(bool)
        )
        X_list = [X_unpacked[i] for i in range(N)]
    else:
        X_list = []

    # Load JSON metadata
    with open(json_path, "r", encoding="utf-8") as f:
        meta_dict = json.load(f)

    # Convert status back to RunStatus enum
    status = RunStatus(meta_dict["status"])
    family = Family(meta_dict["family"])

    # Reconstruct points status enums if present
    points = meta_dict.get("points")
    if points is not None:
        reconstructed_points = []
        for pt in points:
            pt_copy = dict(pt)
            if "status" in pt_copy and pt_copy["status"] is not None:
                pt_copy["status"] = PointStatus(pt_copy["status"])
            reconstructed_points.append(pt_copy)
        points = reconstructed_points

    return SolverResult(
        instance_id=instance_id,
        solver=solver,
        family=family,
        seed=meta_dict.get("seed"),
        X=X_list,
        F=F,
        feasible=feasible,
        status=status,
        runtime_wall_s=meta_dict["runtime_wall_s"],
        runtime_cpu_s=meta_dict["runtime_cpu_s"],
        evaluations=meta_dict.get("evaluations"),
        termination_reason=meta_dict.get("termination_reason", "unknown"),
        model=meta_dict.get("model"),
        points=points,
        metadata=meta_dict.get("metadata", {}),
    )


RUNS_INDEX_HEADER = [
    "run_id",
    "instance_id",
    "regime",
    "solver",
    "family",
    "seed",
    "status",
    "termination_reason",
    "n_solutions",
    "n_feasible",
    "feasibility_rate",
    "evaluations",
    "runtime_wall_s",
    "runtime_cpu_s",
    "model",
]


def init_runs_index(run_dir: Path) -> Path:
    """Initialize runs_index.csv with header if not exists."""
    index_path = run_dir / "runs_index.csv"
    if not index_path.exists():
        index_path.parent.mkdir(parents=True, exist_ok=True)
        with open(index_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(RUNS_INDEX_HEADER)
    return index_path


def append_runs_index(
    run_dir: Path,
    result: SolverResult,
    instance: WAPInstance,
) -> None:
    """Append a run record to runs_index.csv."""
    index_path = init_runs_index(run_dir)

    n_sols = len(result.X)
    n_feas = int(result.feasible.sum()) if n_sols > 0 else 0
    feas_rate = float(n_feas / n_sols) if n_sols > 0 else 0.0

    s_part = f"s{result.seed}" if result.seed is not None else "sNA"
    run_id = f"{result.instance_id}__{result.solver}__{s_part}"

    row = [
        run_id,
        result.instance_id,
        instance.regime,
        result.solver,
        result.family.value,
        "" if result.seed is None else str(result.seed),
        result.status.value,
        result.termination_reason,
        n_sols,
        n_feas,
        f"{feas_rate:.4f}",
        "" if result.evaluations is None else str(result.evaluations),
        f"{result.runtime_wall_s:.6f}" if not math.isnan(result.runtime_wall_s) else "NaN",
        f"{result.runtime_cpu_s:.6f}" if not math.isnan(result.runtime_cpu_s) else "NaN",
        "" if result.model is None else result.model,
    ]

    with open(index_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(row)


def load_summaries(
    run_dir: Path,
    instances: Sequence[WAPInstance] | None = None,
) -> list[Any]:
    """Load RunSummary objects from stored runs for metrics evaluation.

    Parameters
    ----------
    run_dir : Path
    instances : Sequence[WAPInstance] | None

    Returns
    -------
    list[RunSummary]
    """
    from benchzero.metrics.compute import RunSummary

    inst_map = {inst.id: inst for inst in instances} if instances is not None else {}
    index_path = run_dir / "runs_index.csv"
    if not index_path.exists():
        raise FileNotFoundError(f"Runs index not found: {index_path}")

    summaries: list[RunSummary] = []
    with open(index_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            inst_id = row["instance_id"]
            solver = row["solver"]
            seed_str = row["seed"].strip()
            seed = int(seed_str) if seed_str and seed_str != "NA" else None
            status_val = row["status"]
            status = RunStatus(status_val)

            inst = inst_map.get(inst_id)
            n = inst.n if inst else 0
            m = inst.m if inst else 0
            regime = row["regime"]

            not_run = status == RunStatus.NOT_RUN
            error = status == RunStatus.ERROR

            npz_path, json_path = get_run_paths(run_dir, inst_id, solver, seed)

            if not_run:
                feasible_F3 = np.empty((0, 3), dtype=np.float64)
                wall_s = float("nan")
                cpu_s = float("nan")
                n_sols = 0
                n_feas = 0
                evals = None
            elif error:
                feasible_F3 = np.empty((0, 3), dtype=np.float64)
                wall_s = float(row["runtime_wall_s"]) if row["runtime_wall_s"] != "NaN" else 0.0
                cpu_s = float(row["runtime_cpu_s"]) if row["runtime_cpu_s"] != "NaN" else 0.0
                n_sols = int(row["n_solutions"])
                n_feas = int(row["n_feasible"])
                evals = int(row["evaluations"]) if row["evaluations"] else None
            else:
                # Load arrays from .npz
                if npz_path.exists():
                    with np.load(npz_path) as data:
                        F = data["F"]
                        feasible = data["feasible"]
                    if len(feasible) > 0 and np.any(feasible):
                        feasible_F3 = F[feasible, :3]
                    else:
                        feasible_F3 = np.empty((0, 3), dtype=np.float64)
                else:
                    feasible_F3 = np.empty((0, 3), dtype=np.float64)

                wall_s = float(row["runtime_wall_s"]) if row["runtime_wall_s"] != "NaN" else 0.0
                cpu_s = float(row["runtime_cpu_s"]) if row["runtime_cpu_s"] != "NaN" else 0.0
                n_sols = int(row["n_solutions"])
                n_feas = int(row["n_feasible"])
                evals = int(row["evaluations"]) if row["evaluations"] else None

            model = row.get("model") or None

            summaries.append(
                RunSummary(
                    instance_id=inst_id,
                    solver=solver,
                    family=row["family"],
                    seed=seed,
                    status=status_val,
                    feasible_F3=feasible_F3,
                    n_solutions=n_sols,
                    n_feasible=n_feas,
                    runtime_wall_s=wall_s,
                    runtime_cpu_s=cpu_s,
                    evaluations=evals,
                    model=model,
                    not_run=not_run,
                    error=error,
                    regime=regime,
                    n=n,
                    m=m,
                )
            )

    return summaries

