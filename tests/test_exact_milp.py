"""Tests for exact MIQCP/SOCP + augmented epsilon-constraint solver (milp_eps).

Test IDs: SV-50, SV-51, SV-52, SV-53, SV-36, and contract tests SV-01..SV-07.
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
from benchzero.pareto.dominance import dominates
from benchzero.solvers.base import Family, PointStatus, RunStatus, SolverResult
from benchzero.solvers.exact.milp_eps import (
    MODEL_NAME,
    MilpEpsSolver,
    eval_exact_3d,
)
from benchzero.solvers.registry import make_solver


@pytest.fixture
def m1_instance() -> WAPInstance:
    """Medium instance M1 (n=100, m=20)."""
    with open("configs/instances.json", "r") as f:
        inst_defs = json.load(f)["instances"]
    m1_def = next(d for d in inst_defs if d["id"] == "M1")
    return generate_instance(m1_def)


def test_sv50_exact_objective_equivalence(t0_instance: WAPInstance):
    """SV-50: eval_exact_3d reproduces canonical (f1, f2, f3) to 1e-12 across 200 random X."""
    rng = np.random.default_rng(42)
    n, m = t0_instance.n, t0_instance.m

    for _ in range(200):
        X = rng.integers(0, 2, size=(n, m)).astype(bool) & t0_instance.availability
        f1, f2, f3 = eval_exact_3d(t0_instance, X)
        canonical = evaluate(t0_instance, X, lam=1.0)
        np.testing.assert_allclose([f1, f2, f3], canonical[:3], atol=1e-12)


def test_sv51_payoff_solves_equal_bruteforce_minima(
    t0_instance: WAPInstance, default_cfg: ExperimentConfig
):
    """SV-51: SCIP MIQCP payoff solves equal brute-force true minima of f1, f2, f3 to 1e-6 on T0."""
    duration = t0_instance.duration
    capacity = t0_instance.capacity
    staffing = t0_instance.staffing
    avail = t0_instance.availability

    feasible_objs = []
    for idx in range(64):
        bits = [(idx >> k) & 1 for k in range(6)]
        X = np.array(bits).reshape(3, 2).astype(bool)
        if not np.all(X <= avail):
            continue
        if np.any(X @ duration > capacity):
            continue
        if np.any(np.sum(X, axis=0) < staffing):
            continue
        feasible_objs.append(eval_exact_3d(t0_instance, X))

    bf_min_f1 = min(p[0] for p in feasible_objs)
    bf_min_f2 = min(p[1] for p in feasible_objs)
    bf_min_f3 = min(p[2] for p in feasible_objs)

    cfg = dataclasses.replace(default_cfg, eps_grid_size=3)
    solver = MilpEpsSolver(cfg)
    res = solver.run(t0_instance, budget_s=30.0, seed=None)

    payoff = res.metadata["payoff"]
    np.testing.assert_allclose(payoff[0][0], bf_min_f1, atol=1e-6)
    np.testing.assert_allclose(payoff[1][1], bf_min_f2, atol=1e-6)
    np.testing.assert_allclose(payoff[2][2], bf_min_f3, atol=1e-6)


def test_sv52_optimal_points_feasible_and_non_dominated(
    t0_instance: WAPInstance, default_cfg: ExperimentConfig
):
    """SV-52: MIQCP points are feasible (f4 == 0) and Pareto-non-dominated against T0 brute force."""
    feasible_objs = []
    for idx in range(64):
        bits = [(idx >> k) & 1 for k in range(6)]
        X = np.array(bits).reshape(3, 2).astype(bool)
        if (
            np.all(X <= t0_instance.availability)
            and not np.any(X @ t0_instance.duration > t0_instance.capacity)
            and not np.any(np.sum(X, axis=0) < t0_instance.staffing)
        ):
            feasible_objs.append(eval_exact_3d(t0_instance, X))

    cfg = dataclasses.replace(default_cfg, eps_grid_size=5)
    solver = MilpEpsSolver(cfg)
    res = solver.run(t0_instance, budget_s=20.0, seed=None)

    assert res.status == RunStatus.COMPLETED
    assert res.model == MODEL_NAME
    assert res.n_solutions > 0
    assert res.feasibility_rate == 1.0
    assert np.all(res.F[:, 3] == 0.0)

    # Every returned solution is genuinely Pareto optimal among T0 feasible set
    for f_row in res.F[:, :3]:
        assert not any(
            dominates(np.array(bf), f_row) for bf in feasible_objs
        ), f"MIQCP point {f_row} is dominated by a brute-force solution"


def test_sv53_true_std_and_single_thread_telemetry(
    t0_instance: WAPInstance, default_cfg: ExperimentConfig
):
    """SV-53: Solver uses true population std dev f2 (zero proxy gap) and single thread."""
    cfg = dataclasses.replace(default_cfg, eps_grid_size=3)
    solver = MilpEpsSolver(cfg)
    res = solver.run(t0_instance, budget_s=30.0, seed=None)

    assert res.metadata["solver_threads"] == 1
    assert res.metadata["parallel_maxnthreads"] == 1
    assert res.metadata["lp_threads"] == 1
    assert res.metadata["scip_randomseedshift"] == 0
    assert res.metadata["pyscipopt_version"] == "6.3.0"
    assert "scip_version" in res.metadata
    for idx, x in enumerate(res.X):
        f_exp = evaluate(t0_instance, x, lam=cfg.lambda_penalty)
        np.testing.assert_allclose(res.F[idx], f_exp, atol=1e-12)


def test_contract_sv01_to_sv07_milp_eps(
    t0_instance: WAPInstance, default_cfg: ExperimentConfig
):
    """Contract tests SV-01..SV-07 for exact MIQCP milp_eps."""
    cfg = dataclasses.replace(default_cfg, eps_grid_size=3)
    solver = make_solver("milp_eps", cfg)

    # SV-05: deterministic solver raises ConfigError if seed is passed
    with pytest.raises(ConfigError, match="deterministic"):
        solver.run(t0_instance, budget_s=10.0, seed=42)

    res = solver.run(t0_instance, budget_s=15.0, seed=None)

    # SV-01: SolverResult structure
    assert isinstance(res, SolverResult)
    assert len(res.X) == res.F.shape[0] == res.feasible.shape[0]
    assert res.F.shape[1] == 4

    # SV-02: Structure check on all returned X
    for x in res.X:
        check_structure(t0_instance, x)

    # SV-03: F matches evaluate
    for idx, x in enumerate(res.X):
        f_exp = evaluate(t0_instance, x, lam=cfg.lambda_penalty)
        np.testing.assert_allclose(res.F[idx], f_exp, atol=1e-12)

    # SV-04: Telemetry
    assert res.runtime_wall_s > 0.0
    assert res.runtime_cpu_s >= 0.0
    assert res.family == Family.EXACT
    assert res.solver == "milp_eps"

    # SV-07: Exact solver requirements
    assert res.model == MODEL_NAME
    assert res.points is not None
    assert len(res.points) > 0
    valid_statuses = {st.value for st in PointStatus}
    for pt in res.points:
        assert pt["status"] in valid_statuses
        assert pt["wall_s"] >= 0.0


@pytest.mark.slow
def test_sv36_exact_budget_overshoot_guard(
    m1_instance: WAPInstance, default_cfg: ExperimentConfig
):
    """SV-36: Exact solvers: budget_s = 3 on 100x20 instance -> no exception;
    wall <= budget + 10s; status in {COMPLETED, TIME_LIMIT, NO_FEASIBLE_FOUND};
    every recorded point has valid PointStatus.
    """
    cfg = dataclasses.replace(default_cfg, eps_grid_size=3)
    solver = MilpEpsSolver(cfg)
    res = solver.run(m1_instance, budget_s=3.0, seed=None)

    assert res.runtime_wall_s <= 3.0 + 10.0
    assert res.status in {
        RunStatus.COMPLETED,
        RunStatus.TIME_LIMIT,
        RunStatus.NO_FEASIBLE_FOUND,
    }
    assert res.points is not None
    valid_statuses = {st.value for st in PointStatus}
    for pt in res.points:
        assert pt["status"] in valid_statuses
