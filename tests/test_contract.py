"""Tests for solver adapter contracts, result types, registry, and precedence.

Test IDs: SV-01, SV-02, SV-03, SV-04, SV-05, SV-08, SV-09, SV-63, SV-64, AC-P4-2.
See SYSTEM_ARCHITECTURE.md §4.2–4.3, §5 and RESEARCH_SPECIFICATION.md §5.1.
"""

import numpy as np
import pytest

from benchzero.errors import ConfigError, StructuralViolationError
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate
from benchzero.solvers.base import (
    Family,
    PointStatus,
    RawSolve,
    RunStatus,
    SolverAdapter,
    SolverResult,
    derive_run_status,
    guarantee_text,
)
from benchzero.solvers.registry import DISPLAY_NAMES, SOLVER_KEYS


class DummyDeterministicSolver(SolverAdapter):
    """Test solver producing a single deterministic solution."""
    key = "dummy_det"
    display_name = "Dummy Deterministic"
    family = Family.HEURISTIC

    def __init__(self, cfg, solutions=None, raise_exc=False, bad_availability=False):
        super().__init__(cfg)
        self.solutions = solutions
        self.raise_exc = raise_exc
        self.bad_availability = bad_availability

    def _solve(self, instance: WAPInstance, budget_s: float, seed: int | None) -> RawSolve:
        if self.raise_exc:
            raise RuntimeError("Simulated solver crash")

        if self.bad_availability:
            # Return an X with availability violation (worker 2 on task 1 in T0 is False)
            X = np.zeros((instance.n, instance.m), dtype=int)
            X[2, 1] = 1
            return RawSolve(X=[X], status=RunStatus.COMPLETED, evaluations=1, termination_reason="test")

        if self.solutions is not None:
            return RawSolve(X=self.solutions, status=RunStatus.COMPLETED, evaluations=len(self.solutions), termination_reason="test")

        # Default: simple valid solution (row 1 of T0)
        X = np.array([[1, 1], [1, 0], [0, 0]], dtype=int)
        return RawSolve(X=[X], status=RunStatus.COMPLETED, evaluations=1, termination_reason="test")


class DummyStochasticSolver(SolverAdapter):
    """Test solver representing a metaheuristic requiring seed."""
    key = "dummy_stoch"
    display_name = "Dummy Stochastic"
    family = Family.METAHEURISTIC

    def _solve(self, instance: WAPInstance, budget_s: float, seed: int | None) -> RawSolve:
        X = np.array([[1, 1], [1, 0], [0, 0]], dtype=int)
        return RawSolve(X=[X], status=RunStatus.COMPLETED, evaluations=100, termination_reason="eval_budget")


def test_ac_p4_2_solver_keys_order():
    """AC-P4-2: SOLVER_KEYS equals the eight keys of RESEARCH_SPECIFICATION §3 in that order."""
    expected = (
        "milp_eps",
        "cp_lex",
        "greedy_cost",
        "list_balance",
        "nsga2",
        "nsga3",
        "moead",
        "saga",
    )
    assert SOLVER_KEYS == expected
    assert len(DISPLAY_NAMES) == 8
    for k in expected:
        assert k in DISPLAY_NAMES


def test_sv01_to_sv04_adapter_run_contract(t0_instance, default_cfg):
    """SV-01..SV-04: run() returns SolverResult with rescored objectives and valid timings."""
    solver = DummyDeterministicSolver(default_cfg)
    result = solver.run(t0_instance, budget_s=10.0, seed=None)

    # SV-01: SolverResult structure
    assert isinstance(result, SolverResult)
    assert len(result.X) == result.F.shape[0] == result.feasible.shape[0] == 1
    assert result.F.shape[1] == 4

    # SV-02: Feasible mask matches f4 <= feas_tol
    assert np.all(result.feasible == (result.F[:, 3] <= default_cfg.feas_tol))

    # SV-03: Objectives equal shared evaluate()
    expected_F = evaluate(t0_instance, result.X[0], lam=default_cfg.lambda_penalty)
    np.testing.assert_allclose(result.F[0], expected_F, atol=1e-12)

    # SV-04: Timings and metadata
    assert result.runtime_wall_s > 0
    assert result.runtime_cpu_s >= 0
    assert result.family == Family.HEURISTIC
    assert result.solver == "dummy_det"
    assert result.status == RunStatus.COMPLETED


def test_sv05_seed_validation(t0_instance, default_cfg):
    """SV-05: Stochastic with seed=None raises ConfigError; deterministic with seed!=None raises ConfigError."""
    stoch = DummyStochasticSolver(default_cfg)
    with pytest.raises(ConfigError, match="requires a seed"):
        stoch.run(t0_instance, budget_s=5.0, seed=None)

    det = DummyDeterministicSolver(default_cfg)
    with pytest.raises(ConfigError, match="seed must be None"):
        det.run(t0_instance, budget_s=5.0, seed=42)


def test_sv08_exception_handling_yields_error_status(t0_instance, default_cfg):
    """SV-08: An exception inside _solve yields RunStatus.ERROR without propagating."""
    solver = DummyDeterministicSolver(default_cfg, raise_exc=True)
    result = solver.run(t0_instance, budget_s=5.0, seed=None)

    assert result.status == RunStatus.ERROR
    assert result.n_solutions == 0
    assert result.F.shape == (0, 4)
    assert result.feasible.shape == (0,)
    assert "exception" in result.metadata
    assert "Simulated solver crash" in result.metadata["exception"]
    assert "traceback" in result.metadata


def test_sv09_availability_violation_raises_structural_violation_error(t0_instance, default_cfg):
    """SV-09: Solver returning availability violation raises StructuralViolationError."""
    solver = DummyDeterministicSolver(default_cfg, bad_availability=True)
    with pytest.raises(StructuralViolationError, match="C2 violation"):
        solver.run(t0_instance, budget_s=5.0, seed=None)


def test_sv63_guarantee_text_templates():
    """SV-63: guarantee_text returns exact templates per RESEARCH_SPECIFICATION §5.1."""
    # 1. Heuristic / metaheuristic
    heur_res = SolverResult(
        instance_id="T0", solver="greedy_cost", family=Family.HEURISTIC,
        seed=None, X=[], F=np.empty((0, 4)), feasible=np.empty(0, dtype=bool),
        status=RunStatus.COMPLETED, runtime_wall_s=0.1, runtime_cpu_s=0.1,
        evaluations=1, termination_reason="test",
    )
    assert guarantee_text(heur_res) == "no optimality guarantee"

    meta_res = SolverResult(
        instance_id="T0", solver="nsga2", family=Family.METAHEURISTIC,
        seed=1, X=[], F=np.empty((0, 4)), feasible=np.empty(0, dtype=bool),
        status=RunStatus.COMPLETED, runtime_wall_s=0.1, runtime_cpu_s=0.1,
        evaluations=100, termination_reason="test",
    )
    assert guarantee_text(meta_res) == "no optimality guarantee"

    # 2. Exact run summary
    exact_res = SolverResult(
        instance_id="T0", solver="milp_eps", family=Family.EXACT,
        seed=None, X=[], F=np.empty((0, 4)), feasible=np.empty(0, dtype=bool),
        status=RunStatus.COMPLETED, runtime_wall_s=10.0, runtime_cpu_s=10.0,
        evaluations=None, termination_reason="all_points_done",
        model="milp_mad_proxy",
        points=[
            {"point_id": "pt_0", "status": PointStatus.OPTIMAL.value, "mip_gap": 0.0},
            {"point_id": "pt_1", "status": PointStatus.FEASIBLE.value, "mip_gap": 0.05},
            {"point_id": "pt_2", "status": PointStatus.TIME_LIMIT.value},
        ],
    )
    expected_run = (
        "1 of 3 sub-problems proven optimal for model milp_mad_proxy; "
        "the point set is a sample of Pareto-optimal points of that model, "
        "not a proven complete Pareto front"
    )
    assert guarantee_text(exact_res) == expected_run

    # 3. Exact point OPTIMAL
    pt_opt = exact_res.points[0]
    expected_opt = (
        "point pt_0: proven optimal for model milp_mad_proxy "
        "(relative gap ≤ 1e-06); not a statement about the original problem"
    )
    assert guarantee_text(exact_res, point=pt_opt) == expected_opt

    # 4. Exact point FEASIBLE
    pt_feas = exact_res.points[1]
    expected_feas = "point pt_1: feasible for model milp_mad_proxy; optimality not proven (gap 0.05)"
    assert guarantee_text(exact_res, point=pt_feas) == expected_feas

    # 5. Exact point OTHER
    pt_other = exact_res.points[2]
    expected_other = "point pt_2: no solution (time_limit)"
    assert guarantee_text(exact_res, point=pt_other) == expected_other


def test_sv64_status_precedence_rules():
    """SV-64: Status precedence: ERROR > NOT_RUN > INFEASIBLE_INSTANCE > TIME_LIMIT > NO_FEASIBLE_FOUND > COMPLETED."""
    # 1. Exception always wins -> ERROR
    assert derive_run_status(has_exception=True, is_skipped=True, stopped_by_limit=True, n_feasible=5) == RunStatus.ERROR

    # 2. Skipped wins over limit/feasible -> NOT_RUN
    assert derive_run_status(is_skipped=True, stopped_by_limit=True, n_feasible=5) == RunStatus.NOT_RUN

    # 3. Proven infeasible instance -> INFEASIBLE_INSTANCE
    assert derive_run_status(is_proven_infeasible=True, stopped_by_limit=True, n_feasible=0) == RunStatus.INFEASIBLE_INSTANCE

    # 4. Stopped by limit (even if zero feasible solutions) -> TIME_LIMIT
    assert derive_run_status(stopped_by_limit=True, n_feasible=0) == RunStatus.TIME_LIMIT
    assert derive_run_status(stopped_by_limit=True, n_feasible=10) == RunStatus.TIME_LIMIT

    # 5. Normal end with zero feasible solutions -> NO_FEASIBLE_FOUND
    assert derive_run_status(stopped_by_limit=False, n_feasible=0) == RunStatus.NO_FEASIBLE_FOUND

    # 6. Normal end with feasible solutions -> COMPLETED
    assert derive_run_status(stopped_by_limit=False, n_feasible=3) == RunStatus.COMPLETED

