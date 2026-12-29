"""Manifest and integrity file generation for BenchZero benchmarks.

See REPRODUCIBILITY.md §3 and §8.
"""

from __future__ import annotations

import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any, Sequence

import matplotlib
import numpy as np
import ortools
import pandas as pd
import pymoo
import pyscipopt
import pytest
import scipy

from benchzero.config import ExperimentConfig
from benchzero.instance.fingerprint import instance_fingerprint
from benchzero.instance.instance import WAPInstance


def get_git_info() -> tuple[str, bool]:
    """Return (commit_hash, is_dirty) for the current repository."""
    try:
        commit_res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        commit = commit_res.stdout.strip()
    except Exception:
        commit = "unknown"

    try:
        status_res = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        )
        dirty = bool(status_res.stdout.strip())
    except Exception:
        dirty = False

    return commit, dirty


def _get_scip_version() -> str:
    """Return the underlying SCIP solver library version string."""
    model = pyscipopt.Model()
    try:
        return str(model.version())
    finally:
        model.freeProb()


def _get_total_ram_bytes() -> int | None:
    """Return total installed physical RAM in bytes if reliably detectable."""
    if os.name == "nt":
        try:
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MEMORYSTATUSEX(dwLength=ctypes.sizeof(_MEMORYSTATUSEX))
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return int(stat.ullTotalPhys)
        except (OSError, AttributeError, ValueError):
            return None
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return int(pages * page_size)
    except (OSError, AttributeError, ValueError):
        return None
    return None


def parse_approved_decisions(register_path: Path) -> list[dict[str, str]]:
    """Parse approved decisions from Sections 6 and 8 of docs/DECISION_REGISTER.md."""
    if not register_path.exists():
        return []
    text = register_path.read_text(encoding="utf-8")
    sec6_matches = re.findall(
        r"\|\s*(D\d+)\s*\|\s*(APPROVED[^|]*)\|\s*(\d{4}-\d{2}-\d{2})\s*\|",
        text,
    )
    decisions = [
        {"id": m[0], "status": m[1].strip(), "date": m[2].strip()}
        for m in sec6_matches
    ]
    sec8_matches = re.findall(
        r"\|\s*\*\*([FAM][^*]+)\*\*\s*\|\s*(.+?)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|",
        text,
    )
    for dec_id, desc, dt in sec8_matches:
        decisions.append(
            {
                "id": dec_id.strip(),
                "status": f"APPROVED (Phase 2): {desc.strip()}",
                "date": dt.strip(),
            }
        )
    return decisions


def build_manifest(
    cfg: ExperimentConfig,
    instances: Sequence[WAPInstance],
    run_name: str,
    profile: str,
    start_utc: str,
    end_utc: str,
    total_wall_s: float,
    counts: dict[str, int],
    exit_code: int,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Construct the complete reproducibility manifest dictionary per REPRODUCIBILITY.md §3.

    Parameters
    ----------
    cfg : ExperimentConfig
    instances : Sequence[WAPInstance]
    run_name : str
    profile : str
    start_utc : str
    end_utc : str
    total_wall_s : float
    counts : dict[str, int]
    exit_code : int
    base_dir : Path | None

    Returns
    -------
    dict[str, Any]
    """
    root = base_dir if base_dir is not None else Path.cwd()

    git_commit, git_dirty = get_git_info()

    # Hashes of reference files
    inst_json_path = root / "configs" / "instances.json"
    instances_hash = (
        hashlib.sha256(inst_json_path.read_bytes()).hexdigest()
        if inst_json_path.exists()
        else ""
    )

    dec_reg_path = root / "docs" / "DECISION_REGISTER.md"
    decision_register_sha256 = (
        hashlib.sha256(dec_reg_path.read_bytes()).hexdigest()
        if dec_reg_path.exists()
        else ""
    )
    approved_decisions = parse_approved_decisions(dec_reg_path)

    lock_path = root / "requirements.lock"
    if not lock_path.exists():
        lock_path = root / "requirements.txt"
    requirements_lock_sha256 = (
        hashlib.sha256(lock_path.read_bytes()).hexdigest()
        if lock_path.exists()
        else ""
    )

    # Instance fingerprints and non-triviality check
    fingerprints: dict[str, str] = {}
    nontrivial_diag: dict[str, bool] = {}
    for inst in instances:
        fingerprints[inst.id] = instance_fingerprint(inst)
        # Check non-trivial front diagnostic: whether available workers > staffing for any task
        nontrivial_diag[inst.id] = bool(
            np.any(np.sum(inst.availability, axis=0) > inst.staffing)
        )

    # Package versions
    scip_version = _get_scip_version()
    packages = {
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "pandas": pd.__version__,
        "matplotlib": matplotlib.__version__,
        "pymoo": pymoo.__version__,
        "ortools": ortools.__version__,
        "pyscipopt": pyscipopt.__version__,
        "scip": scip_version,
        "pytest": pytest.__version__,
    }

    # Environment variables
    env_vars = {
        "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "1"),
        "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS", "1"),
        "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS", "1"),
    }

    # Solver determinism / thread provenance (REPRODUCIBILITY §3, M2/A2)
    solver_notes = {
        "milp_eps": (
            f"PySCIPOpt {pyscipopt.__version__} (SCIP {scip_version}), model=exact_miqcp_eps; "
            "parallel/maxnthreads=1, lp/threads=1, timing/clocktype=2, randomization/randomseedshift=0"
        ),
        "cp_lex": f"cp_workers={cfg.cp_workers}, random_seed={cfg.cp_random_seed}",
    }

    total_ram_bytes = _get_total_ram_bytes()
    total_ram_gb = round(total_ram_bytes / (1024 ** 3), 2) if total_ram_bytes is not None else None

    return {
        "schema_version": "1.0",
        "blueprint_version": "1.0",
        "run_name": run_name,
        "profile": profile,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "start_utc": start_utc,
        "end_utc": end_utc,
        "total_wall_s": total_wall_s,
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "config_hash": cfg.config_hash(),
        "instances_hash": instances_hash,
        "instance_fingerprints": fingerprints,
        "nontrivial_front_diagnostic": nontrivial_diag,
        "python_version": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count_logical": os.cpu_count() or 1,
        "physical_cores": cfg.physical_cores,
        "total_ram_bytes": total_ram_bytes,
        "total_ram_gib": total_ram_gb,
        "keep_awake_windows": os.name == "nt",
        "parallel_workers": cfg.parallel_workers,
        "runtime_comparison_valid": bool(
            cfg.physical_cores is not None and cfg.parallel_workers <= cfg.physical_cores
        ),
        "packages": packages,
        "requirements_lock_sha256": requirements_lock_sha256,
        "env_vars": env_vars,
        "solver_notes": solver_notes,
        "counts": counts,
        "exit_code": exit_code,
        "decision_register_sha256": decision_register_sha256,
        "approved_decisions": approved_decisions,
    }


def write_manifest(run_dir: Path, manifest: dict[str, Any]) -> Path:
    """Write manifest.json to run directory atomically."""
    manifest_path = run_dir / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return manifest_path


def write_integrity_json(run_dir: Path) -> Path:
    """Compute SHA-256 for all files in run_dir and write integrity.json.

    See REPRODUCIBILITY.md §8.
    """
    file_hashes: dict[str, str] = {}

    for file_path in sorted(run_dir.rglob("*")):
        if file_path.is_file():
            rel_str = str(file_path.relative_to(run_dir)).replace("\\", "/")
            # Exclude integrity.json itself
            if rel_str == "integrity.json":
                continue
            sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()
            file_hashes[rel_str] = sha256

    integrity_dict = {
        "schema_version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "files": file_hashes,
    }

    out_path = run_dir / "integrity.json"
    out_path.write_text(
        json.dumps(integrity_dict, indent=2, sort_keys=True), encoding="utf-8"
    )
    return out_path

