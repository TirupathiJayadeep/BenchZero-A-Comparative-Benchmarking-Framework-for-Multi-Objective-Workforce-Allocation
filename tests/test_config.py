"""Tests for benchzero.config — strict ExperimentConfig loader (U-09)."""

import json
import pytest

from benchzero.config import load_experiment_config, ExperimentConfig
from benchzero.errors import ConfigError


def test_default_config_loads_valid(default_cfg):
    """U-09: Default config loads into an immutable ExperimentConfig."""
    assert isinstance(default_cfg, ExperimentConfig)
    assert default_cfg.schema_version == 2
    assert default_cfg.n_obj == 4
    assert default_cfg.lambda_penalty == 1.0
    assert default_cfg.feas_tol == 1e-9
    assert default_cfg.meta_population == 100
    assert default_cfg.meta_max_evaluations == 30000
    assert default_cfg.meta_budget_seconds == 600.0
    assert default_cfg.exact_budget_seconds == 3600.0
    assert default_cfg.exact_on_large is False
    assert default_cfg.stochastic_seeds == [1, 2, 3]
    assert default_cfg.sbx_pc == 0.9
    assert default_cfg.sbx_eta == 15.0
    assert default_cfg.pm_eta == 20.0
    assert default_cfg.das_dennis_partitions == 6
    assert default_cfg.ref_dirs_method == "energy"
    assert default_cfg.ref_dirs_seed == 1
    assert default_cfg.moead_population == 100
    assert default_cfg.moead_neighbours == 15
    assert default_cfg.moead_prob_neighbor_mating == 0.9
    assert default_cfg.moead_nr == 2
    assert default_cfg.saga_T0 == 0.1
    assert default_cfg.saga_alpha == 0.95
    assert default_cfg.eps_grid_size == 7
    assert default_cfg.eps_delta == 0.001
    assert default_cfg.payoff_fraction == 0.10
    assert default_cfg.mip_rel_gap == 1e-6
    assert default_cfg.cp_workers == 1
    assert default_cfg.cp_random_seed == 0
    assert default_cfg.quant_time_scale == 100
    assert default_cfg.quant_cost_scale == 100
    assert default_cfg.quant_skill_scale == 1000
    assert default_cfg.hv_ref_offset == 1.1
    assert default_cfg.friedman_alpha == 0.05
    assert default_cfg.parallel_workers == 1
    assert default_cfg.job_order_seed == 20260101
    assert "smoke" in default_cfg.profiles


def test_config_hash_deterministic(default_cfg):
    """Config hash is deterministic."""
    h1 = default_cfg.config_hash()
    h2 = default_cfg.config_hash()
    assert h1 == h2
    assert isinstance(h1, str)
    assert len(h1) == 64


def test_config_missing_key_raises(tmp_path, default_cfg):
    """U-09: Missing key raises ConfigError."""
    data = default_cfg.to_dict()
    del data["lambda_penalty"]
    p = tmp_path / "missing.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="Missing required config keys"):
        load_experiment_config(p)


def test_config_unknown_key_raises(tmp_path, default_cfg):
    """U-09: Unknown key raises ConfigError."""
    data = default_cfg.to_dict()
    data["extra_unknown_key"] = 123
    p = tmp_path / "unknown.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="Unknown config keys"):
        load_experiment_config(p)


def test_config_wrong_type_raises(tmp_path, default_cfg):
    """U-09: Wrong type raises ConfigError."""
    data = default_cfg.to_dict()
    data["meta_population"] = "one hundred"  # expected int
    p = tmp_path / "wrong_type.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="expected"):
        load_experiment_config(p)


def test_config_parallel_workers_validation(tmp_path, default_cfg):
    """U-09: Parallel workers validation."""
    data = default_cfg.to_dict()
    # parallel_workers > 1 with physical_cores = None
    data["parallel_workers"] = 4
    data["physical_cores"] = None
    p = tmp_path / "parallel_invalid.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="physical_cores"):
        load_experiment_config(p)

    # parallel_workers >= physical_cores
    data["physical_cores"] = 4
    data["parallel_workers"] = 4
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="physical_cores - 1"):
        load_experiment_config(p)

    # Valid: workers <= physical_cores - 1
    data["parallel_workers"] = 3
    data["physical_cores"] = 4
    p.write_text(json.dumps(data), encoding="utf-8")
    loaded = load_experiment_config(p)
    assert loaded.parallel_workers == 3
    assert loaded.physical_cores == 4

