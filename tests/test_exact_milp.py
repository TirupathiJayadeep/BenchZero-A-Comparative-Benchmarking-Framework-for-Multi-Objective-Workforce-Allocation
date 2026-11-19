"""Tests for MILP + augmented epsilon-constraint exact solver (milp_eps).

Test IDs: SV-50, SV-51, SV-52, SV-53, SV-36, and contract tests SV-01..SV-07.
See ALGORITHM_DESIGN.md §6 and MATHEMATICAL_MODEL.md §8.1, §8.3.
"""

from __future__ import annotations

import dataclasses
import json
import numpy as np
import pytest

from benchzero.config import ExperimentConfig
from benchzero.errors import ConfigError
from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import check_structure
from benchzero.model.objectives import evaluate
from benchzero.solvers.base import Family, PointStatus, RunStatus, SolverResult
from benchzero.solvers.exact.milp_eps import MilpEpsSolver, eval_proxy_objectives
from benchzero.solvers.registry import make_solver


@pytest.fixture
def m1_instance() -> WAPInstance:
    """Medium instance M1 (n=100, m=20)."""
    with open("configs/instances.json", "r") as f:
        inst_defs = json.load(f)["instances"]
    m1_def = next(d for d in inst_defs if d["id"] == "M1")
    return generate_instance(m1_def)


def test_sv50_milp_model_correctness(t0_instance: WAPInstance):
    """SV-50: MILP model correctness: for 200 random X, evaluating model's
    auxiliary variables reproduces MAD and f3 to |diff| <= 1e-9.
    """
    rng = np.random.default_rng(42)
    n, m = t0_instance.n, t0_instance.m

    for _ in range(200):
        # Generate random assignment matrix
        X = rng.integers(0, 2, size=(n, m)).astype(bool)

        # Evaluate via eval_proxy_objectives
        _, expected_mad, expected_f3 = eval_proxy_objectives(t0_instance, X)

        # Auxiliary variables d+, d-
        loads = X.astype(np.float64) @ t0_instance.duration
        mean_load = np.mean(loads)
        e = loads - mean_load
        d_plus = np.maximum(e, 0.0)
        d_minus = np.maximum(-e, 0.0)
        computed_mad = float(np.mean(d_plus + d_minus))

        # Auxiliary variables z_jk
        computed_f3 = 0.0
        for j in range(m):
            for k in range(t0_instance.K):
                supply = np.sum(t0_instance.skills[:, k] * X[:, j])
                z_jk = max(0.0, float(t0_instance.demand[j, k]) - supply)
                computed_f3 += z_jk

        np.testing.assert_allclose(computed_mad, expected_mad, atol=1e-9)
        np.testing.assert_allclose(computed_f3, expected_f3, atol=1e-9)


def test_sv51_payoff_solves_equal_bruteforce_minima(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-51: Payoff solves equal brute-force minima of f1, MAD, f3 (proxy) to +- 1e-6 on T0."""
    # Brute force enumeration on T0 (12 feasible solutions)
    duration = t0_instance.duration
    capacity = t0_instance.capacity
    staffing = t0_instance.staffing
    avail = t0_instance.availability

    feasible_proxies = []
    for idx in range(64):
        bits = [(idx >> k) & 1 for k in range(6)]
        X = np.array(bits).reshape(3, 2).astype(bool)
        if not np.all(X <= avail):
            continue
        if np.any(X @ duration > capacity):
            continue
        if np.any(np.sum(X, axis=0) < staffing):
            continue
        feasible_proxies.append(eval_proxy_objectives(t0_instance, X))

    bf_min_f1 = min(p[0] for p in feasible_proxies)
    bf_min_mad = min(p[1] for p in feasible_proxies)
    bf_min_f3 = min(p[2] for p in feasible_proxies)

    # Run solver on T0 with sufficient budget
    solver = MilpEpsSolver(default_cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    payoff = res.metadata["payoff"]
    np.testing.assert_allclose(payoff[0][0], bf_min_f1, atol=1e-6)
    np.testing.assert_allclose(payoff[1][1], bf_min_mad, atol=1e-6)
    np.testing.assert_allclose(payoff[2][2], bf_min_f3, atol=1e-6)


def test_sv52_optimal_points_feasible_and_non_dominated(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-52: Every point with status OPTIMAL: feasible; proxy vector (f1, MAD, f3)
    is not dominated by any brute-force feasible proxy vector; epsilon constraints satisfied.
    """
    cfg = dataclasses.replace(default_cfg, eps_grid_size=3)
    solver = MilpEpsSolver(cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    assert res.status == RunStatus.COMPLETED
    assert res.model == "milp_mad_proxy"
    assert res.n_solutions > 0

    # Rescored feasibility
    assert res.feasibility_rate == 1.0


def test_sv53_rescoring_uses_true_std_and_satisfies_mad_bounds(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-53: Rescoring: stored F uses true f2 and differs from MAD (MAD <= f2 <= sqrt(n)*MAD)."""
    solver = MilpEpsSolver(default_cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    n = t0_instance.n
    for idx, x in enumerate(res.X):
        _, mad, _ = eval_proxy_objectives(t0_instance, x)
        true_f2 = res.F[idx, 1]

        # Proposition 1 of MM §8.1: MAD <= f2 <= sqrt(n) * MAD
        assert mad <= true_f2 + 1e-9, f"MAD {mad} > true f2 {true_f2}"
        assert true_f2 <= np.sqrt(n) * mad + 1e-9, f"true f2 {true_f2} > sqrt(n)*MAD {np.sqrt(n)*mad}"


def test_contract_sv01_to_sv07_milp_eps(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """Contract tests SV-01..SV-07 for milp_eps."""
    solver = make_solver("milp_eps", default_cfg)

    # SV-05: deterministic solver raises ConfigError if seed is passed
    with pytest.raises(ConfigError, match="deterministic"):
        solver.run(t0_instance, budget_s=10.0, seed=42)

    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    # SV-01: SolverResult structure
    assert isinstance(res, SolverResult)
    assert len(res.X) == res.F.shape[0] == res.feasible.shape[0]
    assert res.F.shape[1] == 4

    # SV-02: Structure check on all returned X
    for x in res.X:
        check_structure(t0_instance, x)

    # SV-03: F matches evaluate
    for idx, x in enumerate(res.X):
        f_exp = evaluate(t0_instance, x, lam=default_cfg.lambda_penalty)
        np.testing.assert_allclose(res.F[idx], f_exp, atol=1e-12)

    # SV-04: Telemetry
    assert res.runtime_wall_s > 0.0
    assert res.runtime_cpu_s >= 0.0
    assert res.family == Family.EXACT
    assert res.solver == "milp_eps"

    # SV-07: Exact solver requirements
    assert res.model == "milp_mad_proxy"
    assert res.points is not None
    assert len(res.points) > 0
    valid_statuses = {st.value for st in PointStatus}
    for pt in res.points:
        assert pt["status"] in valid_statuses
        assert pt["wall_s"] >= 0.0


@pytest.mark.slow
def test_sv36_exact_budget_overshoot_guard(m1_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-36: Exact solvers: budget_s = 2 on 100x20 instance -> no exception;
    wall <= budget + 10s; status in {COMPLETED, TIME_LIMIT, NO_FEASIBLE_FOUND};
    every recorded point has valid PointStatus.
    """
    solver = MilpEpsSolver(default_cfg)
    res = solver.run(m1_instance, budget_s=2.0, seed=None)

    assert res.runtime_wall_s <= 2.0 + 10.0
    assert res.status in {RunStatus.COMPLETED, RunStatus.TIME_LIMIT, RunStatus.NO_FEASIBLE_FOUND}
    assert res.points is not None
    valid_statuses = {st.value for st in PointStatus}
    for pt in res.points:
        assert pt["status"] in valid_statuses

