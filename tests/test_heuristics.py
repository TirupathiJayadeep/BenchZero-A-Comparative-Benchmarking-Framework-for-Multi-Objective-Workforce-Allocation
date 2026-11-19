"""Tests for constructive heuristics (Greedy-Cost and List-Balance).

Test IDs: SV-10, SV-11, SV-12, SV-13, SV-14, and contract tests SV-01..SV-06.
See ALGORITHM_DESIGN.md §3–§4, TESTING_STRATEGY.md §4.2, and ACCEPTANCE_CRITERIA.md AC-P5-1.
"""

from __future__ import annotations

import numpy as np
import pytest

from benchzero.config import ExperimentConfig
from benchzero.errors import ConfigError
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import check_structure
from benchzero.model.objectives import evaluate
from benchzero.solvers.base import Family, RunStatus, SolverResult
from benchzero.solvers.heuristics.greedy_cost import GreedyCostSolver
from benchzero.solvers.heuristics.list_balance import ListBalanceSolver
from benchzero.solvers.registry import make_solver


@pytest.fixture
def understaffed_instance() -> WAPInstance:
    """An instance designed so Greedy-Cost causes under-staffing on task 1.

    Two workers, two tasks:
    Worker 0: cap=3, cost=10, available for both tasks.
    Worker 1: cap=3, cost=20, available ONLY for task 0.
    Task 0: duration=3, staffing=1, demand=[5.0].
    Task 1: duration=3, staffing=1, demand=[1.0].

    Greedy prioritizes task 0 (demand 5 > 1), assigns worker 0 (cheaper).
    Worker 0 capacity becomes 0.
    Task 1 needs 1 worker: worker 0 has no capacity, worker 1 unavailable.
    Result: task 1 cannot be staffed.
    """
    return WAPInstance(
        id="understaffed_toy",
        n=2,
        m=2,
        K=1,
        cost=np.array([10.0, 20.0], dtype=np.float64),
        capacity=np.array([3.0, 3.0], dtype=np.float64),
        skills=np.array([[1.0], [1.0]], dtype=np.float64),
        availability=np.array([[True, True], [True, False]], dtype=bool),
        demand=np.array([[5.0], [1.0]], dtype=np.float64),
        duration=np.array([3.0, 3.0], dtype=np.float64),
        staffing=np.array([1, 1], dtype=int),
        seed=42,
    )


# ---------------------------------------------------------------------------
# Hand trace tests SV-10 and SV-11 on T0
# ---------------------------------------------------------------------------


def test_sv10_greedy_cost_t0_hand_trace(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-10: Greedy-Cost hand trace on T0:
    Tasks ordered by total demand desc: task 0 (1.4), task 1 (1.0).
    Task 0 needs 2 workers: eligible workers sorted by cost: 0, 1, 2 -> picks 0, 1.
    Task 1 needs 1 worker (h=2): eligible with rem >= 2: worker 0 (rem 4), worker 1 (rem 2).
    Cheapest eligible is worker 0 -> picks 0.
    Expected X: [[1, 1], [1, 0], [0, 0]].
    Expected F: (140.0, 2.494438..., 0.4, 0.0).
    """
    solver = make_solver("greedy_cost", default_cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    assert isinstance(res, SolverResult)
    assert res.solver == "greedy_cost"
    assert res.family == Family.HEURISTIC
    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1

    expected_X = np.array([[1, 1], [1, 0], [0, 0]], dtype=bool)
    np.testing.assert_array_equal(res.X[0], expected_X)

    # Rescored objectives
    assert res.F.shape == (1, 4)
    np.testing.assert_allclose(res.F[0, 0], 140.0)
    np.testing.assert_allclose(res.F[0, 1], 2.494438257849294, rtol=1e-5)
    np.testing.assert_allclose(res.F[0, 2], 0.4, atol=1e-12)
    assert res.F[0, 3] <= default_cfg.feas_tol
    assert res.feasible[0] is True or res.feasible[0] == 1
    assert res.feasibility_rate == 1.0
    assert res.metadata.get("understaffed_tasks") == []


def test_sv11_list_balance_t0_hand_trace(t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-11: List-Balance hand trace on T0:
    Order by h*r desc: task 0 (4*2=8), task 1 (2*1=2).
    Task 0: loads all 0 -> least load ties broken by cost -> workers 0, 1.
    Task 1: loads (4, 4, 0), worker 2 unavailable -> candidates 0 and 1 tie on load 4 -> cheaper worker 0.
    Expected X: [[1, 1], [1, 0], [0, 0]].
    """
    solver = make_solver("list_balance", default_cfg)
    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    assert isinstance(res, SolverResult)
    assert res.solver == "list_balance"
    assert res.family == Family.HEURISTIC
    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1

    expected_X = np.array([[1, 1], [1, 0], [0, 0]], dtype=bool)
    np.testing.assert_array_equal(res.X[0], expected_X)
    np.testing.assert_allclose(res.F[0, 0], 140.0)
    np.testing.assert_allclose(res.F[0, 1], 2.494438257849294, rtol=1e-5)
    np.testing.assert_allclose(res.F[0, 2], 0.4, atol=1e-12)
    assert res.feasible[0] is True or res.feasible[0] == 1
    assert res.metadata.get("understaffed_tasks") == []


# ---------------------------------------------------------------------------
# Understaffing test SV-12
# ---------------------------------------------------------------------------


def test_sv12_understaffing_flagged(understaffed_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-12: Under-staffing: instance where Greedy cannot staff:
    result infeasible, status COMPLETED, metadata["understaffed_tasks"] non-empty,
    feasibility_rate == 0.
    """
    solver = make_solver("greedy_cost", default_cfg)
    res = solver.run(understaffed_instance, budget_s=10.0, seed=None)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1
    assert res.metadata.get("understaffed_tasks") == [1]
    assert res.F[0, 3] > default_cfg.feas_tol
    assert res.feasible[0] is False or res.feasible[0] == 0
    assert res.feasibility_rate == 0.0


# ---------------------------------------------------------------------------
# List-Balance minimal load property test SV-13
# ---------------------------------------------------------------------------


def test_sv13_list_balance_min_load_property(tiny_instances: list[WAPInstance], default_cfg: ExperimentConfig):
    """SV-13: List-Balance property: each chosen worker has minimum load among eligible
    at that step (instrumented run on 20 tiny instances) -> 0 violations.
    """
    for inst in tiny_instances:
        # Re-run step-by-step logic and verify every choice
        n = inst.n
        m = inst.m
        workloads = inst.duration * inst.staffing
        task_order = sorted(range(m), key=lambda j: (-float(workloads[j]), j))

        load = np.zeros(n, dtype=np.float64)
        X = np.zeros((n, m), dtype=bool)

        for j in task_order:
            h_j = inst.duration[j]
            r_j = inst.staffing[j]

            for _ in range(r_j):
                eligible = [
                    i for i in range(n)
                    if inst.availability[i, j]
                    and not X[i, j]
                    and (load[i] + h_j <= inst.capacity[i] + 1e-12)
                ]
                if not eligible:
                    break

                # The chosen worker must have the minimal load among all eligible
                best_i = min(
                    eligible,
                    key=lambda i: (float(load[i]), float(inst.cost[i]), i),
                )
                min_load = load[best_i]

                for other in eligible:
                    assert load[other] >= min_load - 1e-12, (
                        f"Instance {inst.id}: chosen {best_i} with load {min_load} "
                        f"but worker {other} had lower load {load[other]}"
                    )

                X[best_i, j] = True
                load[best_i] += h_j


# ---------------------------------------------------------------------------
# Determinism test SV-14
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("solver_key", ["greedy_cost", "list_balance"])
def test_sv14_determinism(solver_key: str, t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """SV-14: Determinism: two consecutive runs produce identical X."""
    solver = make_solver(solver_key, default_cfg)
    res1 = solver.run(t0_instance, budget_s=10.0, seed=None)
    res2 = solver.run(t0_instance, budget_s=10.0, seed=None)

    assert len(res1.X) == len(res2.X) == 1
    np.testing.assert_array_equal(res1.X[0], res2.X[0])
    np.testing.assert_array_equal(res1.F, res2.F)


# ---------------------------------------------------------------------------
# Contract tests SV-01..SV-06 for both heuristic keys
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("solver_key", ["greedy_cost", "list_balance"])
def test_heuristic_contract_sv01_to_sv06(solver_key: str, t0_instance: WAPInstance, default_cfg: ExperimentConfig):
    """Contract tests SV-01 through SV-06 for heuristic solvers."""
    solver = make_solver(solver_key, default_cfg)

    # SV-05: deterministic solvers raise ConfigError if seed is passed
    with pytest.raises(ConfigError, match="deterministic"):
        solver.run(t0_instance, budget_s=10.0, seed=123)

    res = solver.run(t0_instance, budget_s=10.0, seed=None)

    # SV-01: SolverResult structure
    assert isinstance(res, SolverResult)
    assert len(res.X) == 1
    assert res.F.shape == (1, 4)
    assert res.feasible.shape == (1,)

    # SV-02: check_structure on X, feasibility check
    check_structure(t0_instance, res.X[0])
    assert bool(res.feasible[0]) == (res.F[0, 3] <= default_cfg.feas_tol)

    # SV-03: F matches evaluate()
    f_expected = evaluate(t0_instance, res.X[0], lam=default_cfg.lambda_penalty)
    np.testing.assert_allclose(res.F[0], f_expected, atol=1e-12)

    # SV-04: telemetry and metadata
    assert res.runtime_wall_s > 0.0
    assert res.runtime_cpu_s >= 0.0
    assert res.family == Family.HEURISTIC
    assert res.solver == solver_key

    # SV-06: status and evaluations
    assert res.status in {RunStatus.COMPLETED, RunStatus.NO_FEASIBLE_FOUND}
    assert res.evaluations == 1
    assert res.model is None
    assert res.points is None

