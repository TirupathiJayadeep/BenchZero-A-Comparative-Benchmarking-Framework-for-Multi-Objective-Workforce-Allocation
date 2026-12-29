"""Pure metrics computation and aggregation functions.

See BENCHMARK_DESIGN.md §9, PARETO_METRICS.md §8, and SYSTEM_ARCHITECTURE.md §3, §6.
Contains:
- RunSummary: plain dataclass for run metrics evaluation without solver dependencies.
- compute_metrics_table: builds reference front per instance, normalizes, computes 4 indicators.
- aggregate_by_instance_solver: aggregates metrics per (instance, solver) across seeds.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Sequence

import numpy as np
import pandas as pd

from benchzero.errors import MetricsError
from benchzero.metrics.epsilon_indicator import eps_plus
from benchzero.metrics.hypervolume import hv_4d, relative_hv
from benchzero.metrics.igd_plus import igd_plus
from benchzero.metrics.normalization import Normalizer
from benchzero.metrics.reference_front import build_reference_front
from benchzero.metrics.spread import spread_4d
from benchzero.pareto.dominance import non_dominated_set

if TYPE_CHECKING:
    from benchzero.config import ExperimentConfig


@dataclasses.dataclass
class RunSummary:
    """Lightweight summary of a single solver run for 4D metric computation.

    Decouples metrics computation from solver implementation and storage.
    """
    instance_id: str
    solver: str
    family: str
    seed: int | None
    status: str
    F4: np.ndarray  # (M, 4) float64
    n_solutions: int
    n_feasible: int
    runtime_wall_s: float
    runtime_cpu_s: float
    evaluations: int | None
    model: str | None = None
    not_run: bool = False
    error: bool = False
    regime: str = ""
    n: int = 0
    m: int = 0


def _infer_regime(inst_id: str) -> str:
    """Infer regime from instance ID if not explicitly specified."""
    if inst_id.startswith("S"):
        return "small"
    elif inst_id.startswith("M"):
        return "medium"
    elif inst_id.startswith("L"):
        return "large"
    return "unknown"


def compute_metrics_table(
    summaries: Sequence[RunSummary],
    cfg: ExperimentConfig,
    solver_subset: list[str] | None = None,
) -> pd.DataFrame:
    """Compute benchmark metrics table across all runs and instances.

    Parameters
    ----------
    summaries : Sequence[RunSummary]
        List of run summaries.
    cfg : ExperimentConfig
    solver_subset : list[str] | None, optional
        If provided, retains only summaries from these solvers and recomputes
        reference fronts and normalization solely from the retained solvers.

    Returns
    -------
    pd.DataFrame
        Table conforming to BENCHMARK_DESIGN.md §9 schema.
    """
    if not summaries:
        return pd.DataFrame(
            columns=[
                "instance_id", "regime", "n", "m", "solver", "family", "seed",
                "status", "not_run", "error", "n_solutions", "n_feasible",
                "feasibility_rate", "front_size", "ref_front_size",
                "hv_abs_norm", "hv_rel", "igd_plus", "eps_plus", "spread",
                "runtime_wall_s", "runtime_cpu_s", "evaluations", "model",
            ]
        )

    # Filter by solver subset if specified
    if solver_subset is not None:
        subset_set = set(solver_subset)
        summaries = [s for s in summaries if s.solver in subset_set]

    # Group summaries by instance_id preserving insertion order
    instances_order: list[str] = []
    by_instance: dict[str, list[RunSummary]] = {}
    for s in summaries:
        if s.instance_id not in by_instance:
            by_instance[s.instance_id] = []
            instances_order.append(s.instance_id)
        by_instance[s.instance_id].append(s)

    rows: list[dict] = []
    ref_point = np.full(4, cfg.hv_ref_offset, dtype=np.float64)

    for inst_id in instances_order:
        inst_summaries = by_instance[inst_id]

        # Collect 4D solutions for reference front from valid runs
        valid_F4_list: list[np.ndarray] = []
        valid_solvers: list[str] = []
        for s in inst_summaries:
            if s.not_run or s.error or s.status in ("NOT_RUN", "ERROR"):
                continue
            if len(s.F4) > 0:
                valid_F4_list.append(s.F4)
                valid_solvers.append(s.solver)

        if not valid_F4_list:
            raise MetricsError(
                f"Instance '{inst_id}' has no valid solutions across all valid runs"
            )

        # Build empirical 4D reference front and normalizer
        R, _ = build_reference_front(
            valid_F4_list, solver_names=valid_solvers, instance_id=inst_id
        )
        normalizer = Normalizer.from_reference(R)
        R_norm = normalizer.apply(R)
        hv_R = hv_4d(R_norm, ref_point)

        for s in inst_summaries:
            regime = s.regime if s.regime else _infer_regime(s.instance_id)
            feasibility_rate = (
                float(s.n_feasible / s.n_solutions) if s.n_solutions > 0 else 0.0
            )

            # Apply empty-set and status rules per PARETO_METRICS §8
            is_not_run = bool(s.not_run or s.status == "NOT_RUN")
            is_error = bool(s.error or s.status == "ERROR")

            if is_not_run:
                row = {
                    "instance_id": s.instance_id,
                    "regime": regime,
                    "n": s.n,
                    "m": s.m,
                    "solver": s.solver,
                    "family": s.family,
                    "seed": s.seed,
                    "status": s.status,
                    "not_run": True,
                    "error": is_error,
                    "n_solutions": s.n_solutions,
                    "n_feasible": s.n_feasible,
                    "feasibility_rate": float("nan"),
                    "front_size": 0,
                    "ref_front_size": len(R),
                    "hv_abs_norm": float("nan"),
                    "hv_rel": float("nan"),
                    "igd_plus": float("nan"),
                    "eps_plus": float("nan"),
                    "spread": float("nan"),
                    "runtime_wall_s": float("nan"),
                    "runtime_cpu_s": float("nan"),
                    "evaluations": s.evaluations,
                    "model": s.model,
                }
            elif is_error:
                row = {
                    "instance_id": s.instance_id,
                    "regime": regime,
                    "n": s.n,
                    "m": s.m,
                    "solver": s.solver,
                    "family": s.family,
                    "seed": s.seed,
                    "status": s.status,
                    "not_run": False,
                    "error": True,
                    "n_solutions": s.n_solutions,
                    "n_feasible": s.n_feasible,
                    "feasibility_rate": 0.0,
                    "front_size": 0,
                    "ref_front_size": len(R),
                    "hv_abs_norm": 0.0,
                    "hv_rel": 0.0,
                    "igd_plus": float("nan"),
                    "eps_plus": float("nan"),
                    "spread": float("nan"),
                    "runtime_wall_s": s.runtime_wall_s,
                    "runtime_cpu_s": s.runtime_cpu_s,
                    "evaluations": s.evaluations,
                    "model": s.model,
                }
            elif len(s.F4) == 0:
                row = {
                    "instance_id": s.instance_id,
                    "regime": regime,
                    "n": s.n,
                    "m": s.m,
                    "solver": s.solver,
                    "family": s.family,
                    "seed": s.seed,
                    "status": s.status,
                    "not_run": False,
                    "error": False,
                    "n_solutions": s.n_solutions,
                    "n_feasible": s.n_feasible,
                    "feasibility_rate": feasibility_rate,
                    "front_size": 0,
                    "ref_front_size": len(R),
                    "hv_abs_norm": 0.0,
                    "hv_rel": 0.0,
                    "igd_plus": float("nan"),
                    "eps_plus": float("nan"),
                    "spread": float("nan"),
                    "runtime_wall_s": s.runtime_wall_s,
                    "runtime_cpu_s": s.runtime_cpu_s,
                    "evaluations": s.evaluations,
                    "model": s.model,
                }
            else:
                # Non-dominated 4D front (feasible f4=0 or penalized f4>0 fallback)
                A = non_dominated_set(s.F4, unique=True)
                front_size = len(A)
                A_norm = normalizer.apply(A)

                hv_abs = hv_4d(A_norm, ref_point)
                hv_rel_val = (
                    min(1.0, max(0.0, float(hv_abs / hv_R))) if hv_R > 1e-12 else 0.0
                )
                igd_val = igd_plus(A_norm, R_norm)
                eps_val = eps_plus(A_norm, R_norm)
                spread_val = spread_4d(A_norm, R_norm)

                row = {
                    "instance_id": s.instance_id,
                    "regime": regime,
                    "n": s.n,
                    "m": s.m,
                    "solver": s.solver,
                    "family": s.family,
                    "seed": s.seed,
                    "status": s.status,
                    "not_run": False,
                    "error": False,
                    "n_solutions": s.n_solutions,
                    "n_feasible": s.n_feasible,
                    "feasibility_rate": feasibility_rate,
                    "front_size": front_size,
                    "ref_front_size": len(R),
                    "hv_abs_norm": hv_abs,
                    "hv_rel": hv_rel_val,
                    "igd_plus": igd_val,
                    "eps_plus": eps_val,
                    "spread": spread_val,
                    "runtime_wall_s": s.runtime_wall_s,
                    "runtime_cpu_s": s.runtime_cpu_s,
                    "evaluations": s.evaluations,
                    "model": s.model,
                }
            rows.append(row)

    cols = [
        "instance_id", "regime", "n", "m", "solver", "family", "seed",
        "status", "not_run", "error", "n_solutions", "n_feasible",
        "feasibility_rate", "front_size", "ref_front_size",
        "hv_abs_norm", "hv_rel", "igd_plus", "eps_plus", "spread",
        "runtime_wall_s", "runtime_cpu_s", "evaluations", "model",
    ]
    return pd.DataFrame(rows, columns=cols)


def aggregate_by_instance_solver(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate individual runs table by (instance_id, solver) across seeds.

    Computes seed-means for indicators and runtimes, std/min/max for hv_rel.
    Excludes not_run records from runtime aggregates per BENCHMARK_DESIGN.md §9.

    Parameters
    ----------
    df : pd.DataFrame
        Table produced by compute_metrics_table.

    Returns
    -------
    pd.DataFrame
        Aggregated summary table.
    """
    if df.empty:
        return pd.DataFrame()

    group_keys = ["instance_id", "regime", "n", "m", "solver", "family", "model"]

    agg_rows: list[dict] = []
    for keys, grp in df.groupby(group_keys, sort=False, dropna=False):
        inst_id, regime, n, m, solver, family, model = keys

        n_seeds = len(grp)
        valid_runs = grp[~grp["not_run"]]
        all_not_run = bool(grp["not_run"].all())

        mean_wall = (
            float(valid_runs["runtime_wall_s"].mean())
            if not valid_runs.empty
            else float("nan")
        )
        mean_cpu = (
            float(valid_runs["runtime_cpu_s"].mean())
            if not valid_runs.empty
            else float("nan")
        )

        if all_not_run:
            hv_mean = float("nan")
            hv_std = float("nan")
            hv_min = float("nan")
            hv_max = float("nan")
            feas_mean = float("nan")
            front_mean = float("nan")
        else:
            hv_valid = valid_runs["hv_rel"].dropna().to_numpy(dtype=np.float64)
            hv_mean = float(np.mean(hv_valid)) if len(hv_valid) > 0 else float("nan")
            hv_std = float(np.std(hv_valid, ddof=0)) if len(hv_valid) > 1 else 0.0
            hv_min = float(np.min(hv_valid)) if len(hv_valid) > 0 else float("nan")
            hv_max = float(np.max(hv_valid)) if len(hv_valid) > 0 else float("nan")
            feas_mean = float(valid_runs["feasibility_rate"].mean())
            front_mean = float(valid_runs["front_size"].mean())

        agg_rows.append(
            {
                "instance_id": inst_id,
                "regime": regime,
                "n": n,
                "m": m,
                "solver": solver,
                "family": family,
                "model": model,
                "n_seeds": n_seeds,
                "hv_rel": hv_mean,
                "hv_rel_std": hv_std,
                "hv_rel_min": hv_min,
                "hv_rel_max": hv_max,
                "igd_plus": float(grp["igd_plus"].mean()),
                "eps_plus": float(grp["eps_plus"].mean()),
                "spread": float(grp["spread"].mean()),
                "feasibility_rate": feas_mean,
                "front_size": front_mean,
                "ref_front_size": int(grp["ref_front_size"].iloc[0]),
                "runtime_wall_s": mean_wall,
                "runtime_cpu_s": mean_cpu,
                "not_run": all_not_run,
                "error": bool(grp["error"].any()),
            }
        )

    return pd.DataFrame(agg_rows)

