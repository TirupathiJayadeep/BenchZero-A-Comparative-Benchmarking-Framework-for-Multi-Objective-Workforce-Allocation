"""Tests for NSGA-II metaheuristic solver.

Test IDs: SV-30, SV-34, SV-35, SV-40..SV-44, and contract tests SV-01..SV-06.
See ALGORITHM_DESIGN.md §5.1, §5.3 and TESTING_STRATEGY.md §4.4–§4.5.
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
from benchzero.pareto.dominance import dominates, non_dominated_mask
from benchzero.solvers.base import Family, RunStatus, SolverResult
from benchzero.solvers.meta.nsga2 import NSGA2Solver
from benchzero.solvers.registry import make_solver


@pytest.fixture
def m1_instance() -> WAPInstance:
    """Medium instance M1 (n=100, m=20)."""
    with open("configs/instances.json", "r") as f:
        inst_defs = json.load(f)["instances"]
    m1_def = next(d for d in inst_defs if d["id"] == "M1")
    return generate_instance(m1_def)


def test_sv30_nsga2_evaluations_count_and_status(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-30: NSGA-II, pop 30, E = 300 on T0:
    evaluations == 300, status COMPLETED, termination eval_budget.
    """
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)
    solver = NSGA2Solver(cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=42)

    assert isinstance(res, SolverResult)
    assert res.evaluations == 300
    assert res.status == RunStatus.COMPLETED
    assert res.termination_reason == "eval_budget"
    assert res.n_solutions > 0
    assert res.feasibility_rate == 1.0


def test_sv34_time_cap_enforcement(m1_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-34: Time cap: E = 10^9 and budget_s = 0.3 on 100x20 instance:
    status TIME_LIMIT (whether or not feasible solutions found),
    termination time_cap, wall-clock <= 0.3 + 5s.
    """
    cfg = dataclasses.replace(default_cfg, meta_population=100, meta_max_evaluations=10**9)
    solver = NSGA2Solver(cfg)

    t0 = time.perf_counter()
    res = solver.run(m1_instance, budget_s=0.3, seed=42)
    elapsed = time.perf_counter() - t0

    assert res.status == RunStatus.TIME_LIMIT
    assert res.termination_reason == "time_cap"
    assert elapsed <= 0.3 + 5.0, f"Over-budget execution: {elapsed:.2f}s"


def test_sv35_no_early_convergence_stopping(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-35: The early-convergence termination of the old code is absent:
    NSGA-II on T0 with E = 2,000 uses all evaluations (evaluations == 2000).
    """
    cfg = dataclasses.replace(default_cfg, meta_population=100, meta_max_evaluations=2000)
    solver = NSGA2Solver(cfg)
    res = solver.run(t0_instance, budget_s=30.0, seed=42)

    assert res.evaluations == 2000
    assert res.status == RunStatus.COMPLETED
    assert res.termination_reason == "eval_budget"


def test_sv40_sv41_sv44_meta_invariants(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-40, SV-41, SV-44: Feasibility rate, Pareto property, and metadata keys."""
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)
    solver = NSGA2Solver(cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=123)

    # SV-40: All returned solutions are feasible when feasible solutions found
    if res.n_feasible > 0:
        assert res.feasibility_rate == 1.0
        assert np.all(res.feasible)

    # SV-41: Mutually non-dominated and duplicate-free in 4D
    if res.n_solutions > 1:
        f4 = res.all_F4
        mask = non_dominated_mask(f4, unique=True)
        assert np.all(mask), "Returned 4D front contains dominated or duplicate points"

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
        assert k in res.metadata, f"Missing metadata key '{k}'"


def test_sv42_determinism(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-42: Determinism: same seed => identical F."""
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)
    solver = NSGA2Solver(cfg)

    res1 = solver.run(t0_instance, budget_s=10.0, seed=999)
    res2 = solver.run(t0_instance, budget_s=10.0, seed=999)

    assert len(res1.X) == len(res2.X)
    np.testing.assert_array_equal(res1.F, res2.F)
    for x1, x2 in zip(res1.X, res2.X):
        np.testing.assert_array_equal(x1, x2)


def test_sv43_archive_monotonicity(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-43: Archive monotonicity: archive after 2E weakly dominates archive after E with same seed."""
    cfg1 = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=150)
    cfg2 = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)

    res1 = NSGA2Solver(cfg1).run(t0_instance, budget_s=10.0, seed=77)
    res2 = NSGA2Solver(cfg2).run(t0_instance, budget_s=10.0, seed=77)

    # If both found feasible points (or both in fallback): 2E front weakly dominates E front in 4D
    if res1.n_feasible > 0 and res2.n_feasible > 0:
        f1 = res1.feasible_F4
        f2 = res2.feasible_F4
        for p1 in f1:
            assert any(np.all(p2 <= p1 + 1e-12) for p2 in f2), (
                f"Point {p1} from E=150 not weakly dominated by 2E 4D front"
            )
    elif res1.n_solutions > 0 and res2.n_solutions > 0 and res1.n_feasible == 0 and res2.n_feasible == 0:
        f1 = res1.all_F4
        f2 = res2.all_F4
        for p1 in f1:
            assert any(np.all(p2 <= p1 + 1e-12) for p2 in f2), (
                f"Fallback point {p1} from E=150 not weakly dominated by 2E fallback front"
            )


def test_nsga2_contract_sv01_to_sv06(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """Contract tests SV-01..SV-06 for NSGA-II."""
    cfg = dataclasses.replace(default_cfg, meta_population=30, meta_max_evaluations=300)
    solver = make_solver("nsga2", cfg)

    # SV-05: metaheuristics require seed != None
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
    assert res.solver == "nsga2"

    # SV-06: Status and evaluations
    assert res.status in {RunStatus.COMPLETED, RunStatus.TIME_LIMIT, RunStatus.NO_FEASIBLE_FOUND}
    assert res.evaluations == 300
    assert res.model is None
    assert res.points is None

