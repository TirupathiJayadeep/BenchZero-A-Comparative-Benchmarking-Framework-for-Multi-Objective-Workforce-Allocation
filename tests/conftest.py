"""Pytest fixtures and configuration for BenchZero test suite."""

import numpy as np
import pytest

from benchzero.config import load_experiment_config, ExperimentConfig
from benchzero.instance.instance import WAPInstance


@pytest.fixture
def t0_instance() -> WAPInstance:
    """The mandatory T0 worked example from MATHEMATICAL_MODEL.md §11.

    Parameters
    ----------
    n=3, m=2, K=2
    cost = [10, 20, 30]
    capacity = [8, 6, 6]
    duration = [4, 2]
    staffing = [2, 1]
    skills = [[0.9, 0.1], [0.2, 0.8], [0.5, 0.5]]
    demand = [[0.8, 0.6], [0.5, 0.5]]
    availability = [[1, 1], [1, 1], [1, 0]]
    """
    return WAPInstance(
        id="T0",
        n=3,
        m=2,
        K=2,
        cost=np.array([10.0, 20.0, 30.0], dtype=np.float64),
        capacity=np.array([8.0, 6.0, 6.0], dtype=np.float64),
        skills=np.array([[0.9, 0.1], [0.2, 0.8], [0.5, 0.5]], dtype=np.float64),
        availability=np.array([[True, True], [True, True], [True, False]], dtype=bool),
        demand=np.array([[0.8, 0.6], [0.5, 0.5]], dtype=np.float64),
        duration=np.array([4.0, 2.0], dtype=np.float64),
        staffing=np.array([2, 1], dtype=int),
        seed=0,
    )


@pytest.fixture
def tiny_instances() -> list[WAPInstance]:
    """20 small feasible instances for property testing (seeds 0..19)."""
    instances = []
    for s in range(20):
        rng = np.random.default_rng(s)
        n, m, K = 4, 3, 2
        cost = rng.uniform(10.0, 50.0, size=n)
        capacity = rng.uniform(6.0, 12.0, size=n)
        duration = rng.integers(1, 6, size=m).astype(float)
        availability = rng.random(size=(n, m)) < 0.85
        staffing = rng.integers(1, 3, size=m)

        # Ensure staffing <= availability
        for j in range(m):
            if availability[:, j].sum() < staffing[j]:
                avail_idx = np.where(~availability[:, j])[0]
                needed = staffing[j] - availability[:, j].sum()
                availability[avail_idx[:needed], j] = True

        skills = rng.uniform(0.0, 1.5, size=(n, K))
        demand = rng.uniform(0.0, 2.0, size=(m, K))

        inst = WAPInstance(
            id=f"TINY_{s}",
            n=n,
            m=m,
            K=K,
            cost=cost,
            capacity=capacity,
            skills=skills,
            availability=availability,
            demand=demand,
            duration=duration,
            staffing=staffing,
            seed=s,
        )
        instances.append(inst)
    return instances


@pytest.fixture
def default_cfg() -> ExperimentConfig:
    """Default experiment config."""
    return load_experiment_config()


@pytest.fixture
def cfg_fast(default_cfg) -> ExperimentConfig:
    """Fast configuration for tests."""
    return ExperimentConfig(
        schema_version=default_cfg.schema_version,
        n_obj=default_cfg.n_obj,
        lambda_penalty=default_cfg.lambda_penalty,
        feas_tol=default_cfg.feas_tol,
        meta_population=30,
        meta_max_evaluations=600,
        meta_budget_seconds=20.0,
        exact_budget_seconds=30.0,
        exact_on_large=default_cfg.exact_on_large,
        stochastic_seeds=[1],
        sbx_pc=default_cfg.sbx_pc,
        sbx_eta=default_cfg.sbx_eta,
        pm_eta=default_cfg.pm_eta,
        das_dennis_partitions=default_cfg.das_dennis_partitions,
        ref_dirs_method=default_cfg.ref_dirs_method,
        ref_dirs_seed=default_cfg.ref_dirs_seed,
        moead_population=30,
        moead_neighbours=10,
        moead_prob_neighbor_mating=default_cfg.moead_prob_neighbor_mating,
        moead_nr=default_cfg.moead_nr,
        saga_T0=default_cfg.saga_T0,
        saga_alpha=default_cfg.saga_alpha,
        eps_grid_size=3,
        eps_delta=default_cfg.eps_delta,
        payoff_fraction=default_cfg.payoff_fraction,
        mip_rel_gap=default_cfg.mip_rel_gap,
        cp_workers=1,
        cp_random_seed=0,
        quant_time_scale=default_cfg.quant_time_scale,
        quant_cost_scale=default_cfg.quant_cost_scale,
        quant_skill_scale=default_cfg.quant_skill_scale,
        hv_ref_offset=default_cfg.hv_ref_offset,
        friedman_alpha=default_cfg.friedman_alpha,
        physical_cores=default_cfg.physical_cores,
        parallel_workers=1,
        job_order_seed=default_cfg.job_order_seed,
        profiles=default_cfg.profiles,
    )

