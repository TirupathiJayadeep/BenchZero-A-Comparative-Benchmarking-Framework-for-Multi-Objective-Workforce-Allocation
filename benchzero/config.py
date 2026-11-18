"""Configuration loader and ExperimentConfig data model.

Loads and strictly validates experiment parameters from configs/experiment.json.
See SYSTEM_ARCHITECTURE.md §4.4 and BENCHMARK_DESIGN.md §2.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
from typing import Any, Optional

from benchzero.errors import ConfigError

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_DEFAULT_CONFIG_PATH = _ROOT / "configs" / "experiment.json"


@dataclasses.dataclass(frozen=True)
class ExperimentConfig:
    """Immutable experiment configuration.

    Attributes correspond strictly to BENCHMARK_DESIGN.md §2.
    """
    schema_version: int
    lambda_penalty: float
    feas_tol: float
    meta_population: int
    meta_max_evaluations: int
    meta_budget_seconds: float
    exact_budget_seconds: float
    exact_on_large: bool
    stochastic_seeds: list[int]
    sbx_pc: float
    sbx_eta: float
    pm_eta: float
    das_dennis_partitions: int
    moead_neighbours: int
    moead_prob_neighbor_mating: float
    moead_nr: int
    saga_T0: float
    saga_alpha: float
    eps_grid_size: int
    eps_delta: float
    payoff_fraction: float
    mip_rel_gap: float
    cp_workers: int
    cp_random_seed: int
    quant_time_scale: int
    quant_cost_scale: int
    quant_skill_scale: int
    hv_ref_offset: float
    friedman_alpha: float
    physical_cores: Optional[int]
    parallel_workers: int
    job_order_seed: int
    profiles: dict[str, Any] = dataclasses.field(default_factory=dict)

    def config_hash(self) -> str:
        """Return SHA-256 hex digest of the canonical JSON representation (sorted keys)."""
        data = dataclasses.asdict(self)
        canonical_json = json.dumps(data, sort_keys=True, indent=None)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary."""
        return dataclasses.asdict(self)


_EXPECTED_TYPES: dict[str, type | tuple[type, ...]] = {
    "schema_version": int,
    "lambda_penalty": (int, float),
    "feas_tol": (int, float),
    "meta_population": int,
    "meta_max_evaluations": int,
    "meta_budget_seconds": (int, float),
    "exact_budget_seconds": (int, float),
    "exact_on_large": bool,
    "stochastic_seeds": list,
    "sbx_pc": (int, float),
    "sbx_eta": (int, float),
    "pm_eta": (int, float),
    "das_dennis_partitions": int,
    "moead_neighbours": int,
    "moead_prob_neighbor_mating": (int, float),
    "moead_nr": int,
    "saga_T0": (int, float),
    "saga_alpha": (int, float),
    "eps_grid_size": int,
    "eps_delta": (int, float),
    "payoff_fraction": (int, float),
    "mip_rel_gap": (int, float),
    "cp_workers": int,
    "cp_random_seed": int,
    "quant_time_scale": int,
    "quant_cost_scale": int,
    "quant_skill_scale": int,
    "hv_ref_offset": (int, float),
    "friedman_alpha": (int, float),
    "physical_cores": (int, type(None)),
    "parallel_workers": int,
    "job_order_seed": int,
    "profiles": dict,
}


def load_experiment_config(
    config_path: Optional[str | pathlib.Path] = None,
) -> ExperimentConfig:
    """Load and strictly validate an experiment configuration file.

    Parameters
    ----------
    config_path : str or Path, optional
        Path to experiment JSON file. Defaults to configs/experiment.json.

    Returns
    -------
    ExperimentConfig
        Validated immutable configuration.

    Raises
    ------
    ConfigError
        If file is missing, JSON is invalid, keys are missing or unknown,
        or any value violates type or range constraints.
    """
    path = pathlib.Path(config_path) if config_path is not None else _DEFAULT_CONFIG_PATH
    if not path.is_file():
        raise ConfigError(f"Experiment config file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        raise ConfigError(f"Failed to parse experiment config at {path}: {e}") from e

    if not isinstance(data, dict):
        raise ConfigError(f"Experiment config at {path} must be a JSON object, got {type(data)}")

    # Check for missing keys
    missing = set(_EXPECTED_TYPES.keys()) - set(data.keys())
    if missing:
        raise ConfigError(f"Missing required config keys in {path}: {sorted(missing)}")

    # Check for unknown keys
    unknown = set(data.keys()) - set(_EXPECTED_TYPES.keys())
    if unknown:
        raise ConfigError(f"Unknown config keys in {path}: {sorted(unknown)}")

    # Type validation
    for key, expected_type in _EXPECTED_TYPES.items():
        val = data[key]
        # In Python bool is a subclass of int, so explicitly distinguish:
        if expected_type is int and isinstance(val, bool):
            raise ConfigError(f"Config key '{key}' expected int, got bool ({val})")
        if not isinstance(val, expected_type):
            raise ConfigError(f"Config key '{key}' expected {expected_type}, got {type(val)} ({val})")

    # Seeds validation
    seeds = data["stochastic_seeds"]
    if not all(isinstance(s, int) and not isinstance(s, bool) for s in seeds):
        raise ConfigError("All entries in 'stochastic_seeds' must be integers")

    # Parallel workers validation (U-09)
    p_workers = data["parallel_workers"]
    p_cores = data["physical_cores"]

    if p_workers < 1:
        raise ConfigError(f"parallel_workers must be >= 1, got {p_workers}")

    if p_workers > 1 and p_cores is None:
        raise ConfigError("parallel_workers > 1 requires physical_cores to be specified")

    if p_cores is not None:
        if p_cores < 2:
            raise ConfigError(f"physical_cores must be >= 2 if specified, got {p_cores}")
        if p_workers >= p_cores:
            raise ConfigError(
                f"parallel_workers ({p_workers}) must be <= physical_cores - 1 ({p_cores - 1})"
            )

    # Convert numeric fields to explicit types where needed
    return ExperimentConfig(
        schema_version=int(data["schema_version"]),
        lambda_penalty=float(data["lambda_penalty"]),
        feas_tol=float(data["feas_tol"]),
        meta_population=int(data["meta_population"]),
        meta_max_evaluations=int(data["meta_max_evaluations"]),
        meta_budget_seconds=float(data["meta_budget_seconds"]),
        exact_budget_seconds=float(data["exact_budget_seconds"]),
        exact_on_large=bool(data["exact_on_large"]),
        stochastic_seeds=[int(s) for s in data["stochastic_seeds"]],
        sbx_pc=float(data["sbx_pc"]),
        sbx_eta=float(data["sbx_eta"]),
        pm_eta=float(data["pm_eta"]),
        das_dennis_partitions=int(data["das_dennis_partitions"]),
        moead_neighbours=int(data["moead_neighbours"]),
        moead_prob_neighbor_mating=float(data["moead_prob_neighbor_mating"]),
        moead_nr=int(data["moead_nr"]),
        saga_T0=float(data["saga_T0"]),
        saga_alpha=float(data["saga_alpha"]),
        eps_grid_size=int(data["eps_grid_size"]),
        eps_delta=float(data["eps_delta"]),
        payoff_fraction=float(data["payoff_fraction"]),
        mip_rel_gap=float(data["mip_rel_gap"]),
        cp_workers=int(data["cp_workers"]),
        cp_random_seed=int(data["cp_random_seed"]),
        quant_time_scale=int(data["quant_time_scale"]),
        quant_cost_scale=int(data["quant_cost_scale"]),
        quant_skill_scale=int(data["quant_skill_scale"]),
        hv_ref_offset=float(data["hv_ref_offset"]),
        friedman_alpha=float(data["friedman_alpha"]),
        physical_cores=int(data["physical_cores"]) if data["physical_cores"] is not None else None,
        parallel_workers=int(data["parallel_workers"]),
        job_order_seed=int(data["job_order_seed"]),
        profiles=dict(data["profiles"]),
    )


load_config = load_experiment_config
try:
    _default_cfg = load_experiment_config()
    LAMBDA_PENALTY: float = _default_cfg.lambda_penalty
    FEAS_TOL: float = _default_cfg.feas_tol
    META_BUDGET_S: float = _default_cfg.meta_budget_seconds
    EXACT_BUDGET_S: float = _default_cfg.exact_budget_seconds
    META_POP: int = _default_cfg.meta_population
    META_EVALS: int = _default_cfg.meta_max_evaluations
    META_GEN: int = 300  # legacy alias
    SBX_PC: float = _default_cfg.sbx_pc
    SBX_ETA: float = _default_cfg.sbx_eta
    PM_ETA: float = _default_cfg.pm_eta
    EPS_GRID_SIZE: int = _default_cfg.eps_grid_size
    EPS_DELTA: float = _default_cfg.eps_delta
    HV_REF_OFFSET: float = _default_cfg.hv_ref_offset
    MOEAD_NEIGHBOURS: int = _default_cfg.moead_neighbours
    SAGA_T0_FACTOR: float = _default_cfg.saga_T0
    SAGA_ALPHA: float = _default_cfg.saga_alpha
    STOCHASTIC_SEEDS: list[int] = _default_cfg.stochastic_seeds
    PARALLEL_WORKERS: int = _default_cfg.parallel_workers
    EXACT_ON_LARGE: bool = _default_cfg.exact_on_large
except Exception:
    pass
