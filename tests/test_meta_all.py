"""Tests for NSGA-III, MOEA/D, and SA-GA metaheuristic solvers.

Test IDs: SV-31, SV-32, SV-33, SV-34, SV-40..SV-44, and contract tests SV-01..SV-06.
See ALGORITHM_DESIGN.md §5.4–§5.6, TESTING_STRATEGY.md §4.4–§4.5, and ACCEPTANCE_CRITERIA.md AC-P8-1, AC-P8-2.
"""

from __future__ import annotations

import dataclasses
import json
import time

import numpy as np
import pytest

from benchzero.config import ExperimentConfig
from benchzero.errors import ConfigError
from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import check_structure
from benchzero.model.objectives import evaluate
from benchzero.pareto.dominance import non_dominated_mask
from benchzero.solvers.base import Family, RunStatus, SolverResult
from benchzero.solvers.registry import make_solver


@pytest.fixture
def m1_instance() -> WAPInstance:
    """Medium instance M1 (n=100, m=20)."""
    with open("configs/instances.json", "r") as f:
        inst_defs = json.load(f)["instances"]
    m1_def = next(d for d in inst_defs if d["id"] == "M1")
    return generate_instance(m1_def)


# ---------------------------------------------------------------------------
# Budget and evaluation counting tests SV-31 .. SV-33
# ---------------------------------------------------------------------------


def test_sv31_nsga3_evaluations_count(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-31: NSGA-III, pop 30, E = 300 on T0:
    evaluations == 300, status COMPLETED, termination eval_budget.
    """
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)
    solver = make_solver("nsga3", cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=42)

    assert isinstance(res, SolverResult)
    assert res.evaluations == 300
    assert res.status == RunStatus.COMPLETED
    assert res.termination_reason == "eval_budget"
    assert res.n_solutions > 0
    assert res.feasibility_rate == 1.0


def test_sv32_moead_evaluations_count_mid_sweep(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-32: MOEA/D (N = 100), E = 300: evaluations == 300 (mid-sweep stop)."""
    cfg = dataclasses.replace(default_cfg, meta_max_evaluations=300)
    solver = make_solver("moead", cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=42)

    assert isinstance(res, SolverResult)
    assert res.evaluations == 300
    assert res.status == RunStatus.COMPLETED
    assert res.termination_reason == "eval_budget"
    assert res.metadata["population"] == cfg.moead_population


def test_sv33_saga_evaluations_count(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-33: SA-GA, pop 10, E = 205: evaluations == 205."""
    cfg = dataclasses.replace(default_cfg, meta_population=10, meta_max_evaluations=205)
    solver = make_solver("saga", cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=42)

    assert isinstance(res, SolverResult)
    assert res.evaluations == 205
    assert res.status == RunStatus.COMPLETED
    assert res.termination_reason == "eval_budget"


# ---------------------------------------------------------------------------
# Time cap test SV-34
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("solver_key", ["nsga3", "moead", "saga"])
def test_sv34_time_cap_enforcement_all(solver_key: str, m1_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-34: Time cap on metaheuristics with E = 10^9 and budget_s = 0.3 on M1:
    status TIME_LIMIT, termination time_cap, wall <= 0.3 + 5s.
    """
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=10**9)
    solver = make_solver(solver_key, cfg)

    t0 = time.perf_counter()
    res = solver.run(m1_instance, budget_s=0.3, seed=42)
    elapsed = time.perf_counter() - t0

    assert res.status == RunStatus.TIME_LIMIT
    assert res.termination_reason == "time_cap"
    assert elapsed <= 0.3 + 5.0, f"{solver_key} over budget: {elapsed:.2f}s"


# ---------------------------------------------------------------------------
# Invariants tests SV-40 .. SV-44
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("solver_key", ["nsga3", "moead", "saga"])
def test_meta_invariants_sv40_to_sv44(solver_key: str, t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-40..SV-44: Invariants for nsga3, moead, saga in 4D."""
    pop = default_cfg.moead_population if solver_key == "moead" else 30
    cfg = dataclasses.replace(default_cfg, meta_population=pop, meta_max_evaluations=200)
    solver = make_solver(solver_key, cfg)

    # SV-42: Determinism
    res1 = solver.run(t0_instance, budget_s=10.0, seed=123)
    res2 = solver.run(t0_instance, budget_s=10.0, seed=123)

    assert len(res1.X) == len(res2.X)
    np.testing.assert_array_equal(res1.F, res2.F)
    for x1, x2 in zip(res1.X, res2.X):
        np.testing.assert_array_equal(x1, x2)

    # SV-40: All returned solutions are feasible when feasible solutions found
    if res1.n_feasible > 0:
        assert res1.feasibility_rate == 1.0
        assert np.all(res1.feasible)

    # SV-41: Mutually non-dominated and duplicate-free in 4D
    if res1.n_solutions > 1:
        mask = non_dominated_mask(res1.all_F4, unique=True)
        assert np.all(mask), f"{solver_key} 4D front has dominated or duplicate points"

    # SV-44: Metadata keys present
    expected_keys = {
        "population",
        "E",
        "final_population_feasible_fraction",
        "archive_size",
        "generations_completed",
        "pymoo_version",
    }
    for k in expected_keys:
        assert k in res1.metadata, f"{solver_key} missing metadata key '{k}'"

    # SV-43: Archive monotonicity
    cfg_more = dataclasses.replace(default_cfg, meta_population=pop, meta_max_evaluations=300)
    res_more = make_solver(solver_key, cfg_more).run(t0_instance, budget_s=10.0, seed=123)

    if res1.n_feasible > 0 and res_more.n_feasible > 0:
        f1 = res1.feasible_F4
        f_more = res_more.feasible_F4
        for p1 in f1:
            weakly_dominated = any(np.all(p2 <= p1 + 1e-12) for p2 in f_more)
            assert weakly_dominated, f"{solver_key}: point {p1} not weakly dominated by more-evaluations 4D front"
    elif res1.n_solutions > 0 and res_more.n_solutions > 0 and res1.n_feasible == 0 and res_more.n_feasible == 0:
        f1 = res1.all_F4
        f_more = res_more.all_F4
        for p1 in f1:
            weakly_dominated = any(np.all(p2 <= p1 + 1e-12) for p2 in f_more)
            assert weakly_dominated, f"{solver_key}: fallback point {p1} not weakly dominated"


# ---------------------------------------------------------------------------
# Contract tests SV-01 .. SV-06
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("solver_key", ["nsga3", "moead", "saga"])
def test_contract_sv01_to_sv06_meta(solver_key: str, t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """Contract tests SV-01..SV-06 for nsga3, moead, saga."""
    pop = default_cfg.moead_population if solver_key == "moead" else 30
    cfg = dataclasses.replace(default_cfg, meta_population=pop, meta_max_evaluations=150)
    solver = make_solver(solver_key, cfg)

    # SV-05: metaheuristics require a seed
    with pytest.raises(ConfigError, match="requires a seed"):
        solver.run(t0_instance, budget_s=10.0, seed=None)

    res = solver.run(t0_instance, budget_s=10.0, seed=42)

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
    assert res.family == Family.METAHEURISTIC
    assert res.solver == solver_key

    # SV-06: Status and evaluations
    assert res.status in {RunStatus.COMPLETED, RunStatus.TIME_LIMIT, RunStatus.NO_FEASIBLE_FOUND}
    assert res.evaluations == 150
    assert res.model is None
    assert res.points is None


def test_a4_no_capacity_repair_and_penalized_fallback(default_cfg: ExperimentConfig):
    """Verify A4: decode_single does not repair capacity, and metaheuristics return penalized f4 > 0 fallback."""
    from benchzero.solvers.meta.common import decode_single

    tight_inst = WAPInstance(
        id="A4_TIGHT",
        n=2,
        m=2,
        K=2,
        cost=np.array([10.0, 20.0]),
        capacity=np.array([1.0, 1.0]),  # Below duration 4.0 -> every non-trivial assignment violates capacity
        skills=np.array([[0.9, 0.1], [0.2, 0.8]]),
        availability=np.ones((2, 2), dtype=bool),
        demand=np.array([[0.8, 0.6], [0.5, 0.5]]),
        duration=np.array([4.0, 4.0]),
        staffing=np.array([1, 1], dtype=int),
        seed=0,
    )
    # decode_single preserves x>=0.5 without stripping capacity-overloaded tasks
    decoded = decode_single(np.ones(4), tight_inst)
    assert np.all(decoded)

    # All 4 metaheuristics return penalized f4 > 0 fallback points instead of empty fronts
    for solver_key in ("nsga2", "nsga3", "moead", "saga"):
        pop = default_cfg.moead_population if solver_key == "moead" else 20
        cfg = dataclasses.replace(default_cfg, meta_population=pop, meta_max_evaluations=pop)
        res = make_solver(solver_key, cfg).run(tight_inst, budget_s=10.0, seed=42)
        assert res.status == RunStatus.NO_FEASIBLE_FOUND
        assert res.n_solutions > 0
        assert res.n_feasible == 0
        assert np.all(res.F[:, 3] > cfg.feas_tol)
        assert np.all(non_dominated_mask(res.all_F4, unique=True))

