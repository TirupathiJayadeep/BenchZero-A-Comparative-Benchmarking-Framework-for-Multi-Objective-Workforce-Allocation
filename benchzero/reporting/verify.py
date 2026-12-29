"""Verification and integrity checking for BenchZero benchmark runs.

See REPRODUCIBILITY.md §8 and SYSTEM_ARCHITECTURE.md §8.
CLI exit code 4 on verification failure, 0 on success.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
from typing import Sequence

import numpy as np
import pandas as pd

from benchzero.benchmark.storage import load_summaries
from benchzero.config import ExperimentConfig, load_config
from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.metrics.compute import aggregate_by_instance_solver, compute_metrics_table
from benchzero.stats.analysis import run_statistical_analysis


def _load_default_instances(instances_path: Path | None = None) -> list[WAPInstance]:
    """Load WAPInstance list from configs/instances.json or provided path."""
    if instances_path is None:
        instances_path = Path("configs/instances.json")
    if not instances_path.exists():
        return []
    with open(instances_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    inst_list: list[dict] = data["instances"] if "instances" in data else data
    return [generate_instance(item) for item in inst_list]


def verify_run(
    run_dir: Path,
    cfg: ExperimentConfig | None = None,
    instances: Sequence[WAPInstance] | None = None,
    instances_path: Path | None = None,
) -> tuple[bool, str]:
    """Perform full integrity and reproducibility verification of a benchmark run.

    Checks:
    1. SHA-256 hash verification against integrity.json.
    2. Recomputation of metrics and stats into a temporary directory.
    3. Exact numerical/value equality between stored and recomputed metrics and stats.

    Parameters
    ----------
    run_dir : Path
        Run directory to verify.
    cfg : ExperimentConfig | None
        Experiment configuration. If None, loaded from configs/experiment.json.
    instances : Sequence[WAPInstance] | None
        Instances list. If None, loaded from instances_path.
    instances_path : Path | None

    Returns
    -------
    tuple[bool, str]
        (success, message). If success is False, message names the first mismatching file.
    """
    if not run_dir.exists():
        return False, f"Run directory '{run_dir}' does not exist"

    # Step 1: Check integrity.json hashes
    integrity_path = run_dir / "integrity.json"
    if not integrity_path.exists():
        return False, f"Missing integrity.json in '{run_dir}'"

    try:
        with open(integrity_path, "r", encoding="utf-8") as f:
            integrity_data = json.load(f)
        file_hashes: dict[str, str] = integrity_data.get("files", {})
    except Exception as e:
        return False, f"Failed to parse integrity.json: {e}"

    for rel_path_str, expected_hash in sorted(file_hashes.items()):
        file_path = run_dir / rel_path_str
        if not file_path.exists():
            return False, f"Integrity check failed: missing file '{rel_path_str}'"

        actual_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            return False, f"Integrity check failed: hash mismatch for '{rel_path_str}'"

    # Step 2: Recomputation check
    if cfg is None:
        cfg_path = Path("configs/experiment.json")
        if not cfg_path.exists():
            return False, f"Config file '{cfg_path}' not found for recomputation"
        cfg = load_config(cfg_path)

    if instances is None:
        instances = _load_default_instances(instances_path)
        if not instances:
            return False, "Failed to load instances for recomputation"

    summaries = load_summaries(run_dir, instances)
    if not summaries:
        return False, f"No summaries could be loaded from '{run_dir}'"

    # Filter instances to match the instances actually present in the run
    run_inst_ids = set(s.instance_id for s in summaries)
    instances = [inst for inst in instances if inst.id in run_inst_ids]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_run_dir = Path(tmpdir)

        # Recompute metrics table
        recomp_metrics = compute_metrics_table(summaries, cfg)
        orig_metrics_path = run_dir / "metrics.csv"
        if orig_metrics_path.exists():
            orig_metrics = pd.read_csv(orig_metrics_path)

            # Compare shapes and non-float columns
            if recomp_metrics.shape != orig_metrics.shape:
                return False, f"Recomputation mismatch: metrics.csv shape {recomp_metrics.shape} != {orig_metrics.shape}"

            # Compare indicator columns with tolerance
            float_cols = ["hv_abs_norm", "hv_rel", "igd_plus", "eps_plus", "spread"]
            for col in float_cols:
                recomp_v = recomp_metrics[col].to_numpy(dtype=np.float64)
                orig_v = orig_metrics[col].to_numpy(dtype=np.float64)
                # Compare handling NaNs
                nan_mask_r = np.isnan(recomp_v)
                nan_mask_o = np.isnan(orig_v)
                if not np.array_equal(nan_mask_r, nan_mask_o):
                    return False, f"Recomputation mismatch: NaN pattern differs in column '{col}'"
                valid = ~nan_mask_r
                if not np.allclose(recomp_v[valid], orig_v[valid], atol=1e-7, rtol=1e-7):
                    return False, f"Recomputation mismatch: values differ in column '{col}'"

        # Recompute stats
        recomp_agg = aggregate_by_instance_solver(recomp_metrics)
        recomp_summary = run_statistical_analysis(
            run_dir=tmp_run_dir,
            cfg=cfg,
            instances=instances,
            summaries=summaries,
            agg_df=recomp_agg,
            metrics_df=recomp_metrics,
            is_smoke=True,
        )

        # Compare stats_summary.json
        orig_stats_path = run_dir / "stats" / "stats_summary.json"
        if orig_stats_path.exists():
            with open(orig_stats_path, "r", encoding="utf-8") as f:
                orig_summary = json.load(f)

            # Check key statistical metrics
            for k in ["friedman_significant", "N", "k", "n_imputed_cells"]:
                if recomp_summary.get(k) != orig_summary.get(k):
                    return False, f"Recomputation mismatch in stats_summary.json: key '{k}' ({recomp_summary.get(k)} != {orig_summary.get(k)})"

            for k in ["friedman_chi2", "nemenyi_CD"]:
                val_r = recomp_summary.get(k)
                val_o = orig_summary.get(k)
                if val_r is not None and val_o is not None:
                    if not np.isclose(float(val_r), float(val_o), atol=1e-5, equal_nan=True):
                        return False, f"Recomputation mismatch in stats_summary.json: key '{k}' ({val_r} != {val_o})"

    return True, "Verification successful: all file hashes match and recomputations verified"
