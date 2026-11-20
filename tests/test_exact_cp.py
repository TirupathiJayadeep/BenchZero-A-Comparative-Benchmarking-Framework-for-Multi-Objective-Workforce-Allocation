"""Tests for CP Model with Lexicographic Ordering (cp_lex).

Validates:
- SV-54: CP-lex equals brute-force lexicographic minimum on quantized instance
- SV-55: CP-lex points are Pareto-optimal for quantized true-std model
- SV-56: Returns at most 6 distinct points
- SV-57: Determinism with cp_workers=1
- SV-58: int64 overflow guard raises SolverError
- SV-61: CP-SAT status mapping
- SV-62: RunStatus derivation (INFEASIBLE_INSTANCE, TIME_LIMIT, NO_FEASIBLE_FOUND, COMPLETED)
- SV-70 to SV-75: Edge-case instances
- SV-36: Budget overshoot guard
- Contract tests: Seed handling
"""

import time
import numpy as np
import pytest
from ortools.sat.python import cp_model

from benchzero.config import load_config
from benchzero.errors import ConfigError, SolverError
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import PointStatus, RunStatus
from benchzero.solvers.exact.cp_lex import (
    CpLexSolver,
    build_cp_base_model,
    map_cp_status,
)
from benchzero.solvers.exact.quantize import (
    compute_quantized_objectives,
    is_quantized_feasible,
    quantize_instance,
)


def _make_t0_instance() -> WAPInstance:
    """Canonical worked example T0 instance (MATHEMATICAL_MODEL.md §11)."""
    return WAPInstance(
        id="T0",
        n=3,
        m=2,
        K=2,
        duration=np.array([4.0, 2.0], dtype=np.float64),
        capacity=np.array([8.0, 6.0, 6.0], dtype=np.float64),
        cost=np.array([10.0, 20.0, 30.0], dtype=np.float64),
        skills=np.array([[0.9, 0.1], [0.2, 0.8], [0.5, 0.5]], dtype=np.float64),
        demand=np.array([[0.8, 0.6], [0.5, 0.5]], dtype=np.float64),
        staffing=np.array([2, 1], dtype=np.int64),
        availability=np.array([[1, 1], [1, 1], [1, 0]], dtype=bool),
        seed=0,
        config={},
    )


def test_sv54_sv55_sv56_cp_lex_on_t0_oracle():
    """SV-54, SV-55, SV-56: Verify CP-lex on T0 against brute force.

    - SV-54: CP-lex result matches brute force lexicographic minimum for all 6 orders
    - SV-55: Returned points are Pareto-optimal on quantized true-std model
    - SV-56: At most 6 distinct points returned
    """
    inst = _make_t0_instance()
    q = quantize_instance(inst)

    # 1. Brute-force enumerate all 2^(n*m) = 64 matrices
    feasible_data = []
    for idx in range(1 << (inst.n * inst.m)):
        bits = [(idx >> k) & 1 for k in range(inst.n * inst.m)]
        X = np.array(bits).reshape(inst.n, inst.m)
        if is_quantized_feasible(q, X):
            f1, V, f3 = compute_quantized_objectives(q, X)
            feasible_data.append({"X": X, "F1": f1, "V": V, "F3": f3})

    assert len(feasible_data) == 12, "T0 has exactly 12 quantized-feasible solutions"

    # 2. Run CpLexSolver
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=15.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) <= 6, f"SV-56 failed: returned {len(res.X)} points, expected <= 6"
    assert len(res.X) > 0

    # 3. SV-54 check for each ordering
    points = res.metadata["stage_records"]
    assert res.metadata["n_stages_attempted"] == 18

    # Check points records against brute-force lexicographic minimum
    order_names = [
        ("F1", "V", "F3"),
        ("F1", "F3", "V"),
        ("V", "F1", "F3"),
        ("V", "F3", "F1"),
        ("F3", "F1", "V"),
        ("F3", "V", "F1"),
    ]

    for pt in res.points:
        order = tuple(pt["order"])
        assert pt["status"] == PointStatus.OPTIMAL

        # Compute brute force minimum for this ordering
        sorted_bf = sorted(
            feasible_data,
            key=lambda d: (d[order[0]], d[order[1]], d[order[2]]),
        )
        best_bf = sorted_bf[0]

        # Exact integer equality (SV-54)
        bf_vals = [best_bf["F1"], best_bf["V"], best_bf["F3"]]
        assert pt["f_solved"] == bf_vals, (
            f"SV-54 mismatch for order {order}: CP got {pt['f_solved']}, BF got {bf_vals}"
        )

    # 4. SV-55: None of the returned points should be dominated by any brute force solution
    bf_matrix = np.array([[d["F1"], d["V"], d["F3"]] for d in feasible_data])
    for pt in res.points:
        sol_vec = np.array(pt["f_solved"])
        # Check if any bf solution strictly dominates sol_vec
        dominates_sol = np.all(bf_matrix <= sol_vec, axis=1) & np.any(
            bf_matrix < sol_vec, axis=1
        )
        assert not np.any(dominates_sol), f"SV-55 failed: point {pt['f_solved']} is dominated"


def test_sv57_determinism():
    """SV-57: cp_workers=1 produces identical X lists across two runs on T0."""
    inst = _make_t0_instance()
    cfg = load_config()
    solver1 = CpLexSolver(cfg)
    solver2 = CpLexSolver(cfg)

    res1 = solver1.run(inst, budget_s=10.0)
    res2 = solver2.run(inst, budget_s=10.0)

    assert len(res1.X) == len(res2.X)
    for x1, x2 in zip(res1.X, res2.X):
        assert np.array_equal(x1, x2)


def test_sv58_int64_overflow_guard():
    """SV-58: int64 overflow guard: synthetic instance with n * sum(c'^2) >= 2^62 raises SolverError."""
    # Create an instance with huge capacity such that max_V >= 2^62
    inst = _make_t0_instance()
    q = quantize_instance(inst)

    # Artificially set capacity huge
    huge_c = np.array([1 << 31, 1 << 31, 1 << 31], dtype=object)
    from benchzero.solvers.exact.quantize import QuantizedInstance

    q_huge = QuantizedInstance(
        n=q.n,
        m=q.m,
        K=q.K,
        h_prime=q.h_prime,
        c_prime=huge_c,
        rho_prime=q.rho_prime,
        s_prime=q.s_prime,
        d_prime=q.d_prime,
        r=q.r,
        availability=q.availability,
        max_abs_rounding_error=q.max_abs_rounding_error,
    )

    with pytest.raises(SolverError, match="quantized variance overflow"):
        build_cp_base_model(q_huge)


def test_sv61_status_mapping():
    """SV-61: CP-SAT status mapping rules."""
    assert map_cp_status(cp_model.OPTIMAL, 1.0, 10.0) == PointStatus.OPTIMAL
    assert map_cp_status(cp_model.FEASIBLE, 1.0, 10.0) == PointStatus.FEASIBLE
    assert map_cp_status(cp_model.INFEASIBLE, 1.0, 10.0) == PointStatus.INFEASIBLE
    assert map_cp_status(cp_model.MODEL_INVALID, 1.0, 10.0) == PointStatus.MODEL_INVALID

    # UNKNOWN with elapsed >= 0.95 * limit -> TIME_LIMIT
    assert map_cp_status(cp_model.UNKNOWN, 9.6, 10.0) == PointStatus.TIME_LIMIT
    assert map_cp_status(cp_model.UNKNOWN, 9.5, 10.0) == PointStatus.TIME_LIMIT

    # UNKNOWN with elapsed < 0.95 * limit -> UNKNOWN
    assert map_cp_status(cp_model.UNKNOWN, 5.0, 10.0) == PointStatus.UNKNOWN


def test_sv70_infeasible_instance():
    """SV-70: Truly infeasible instance (worker capacity < task duration).

    cp_lex must return INFEASIBLE_INSTANCE with empty X.
    """
    inst = WAPInstance(
        id="infeasible_test",
        n=2,
        m=2,
        K=1,
        cost=np.array([10.0, 20.0], dtype=np.float64),
        capacity=np.array([1.0, 1.0], dtype=np.float64),  # Too small for duration 5.0
        skills=np.ones((2, 1), dtype=np.float64),
        availability=np.ones((2, 2), dtype=bool),
        demand=np.zeros((2, 1), dtype=np.float64),
        duration=np.array([5.0, 5.0], dtype=np.float64),  # Requires 5.0 > 1.0
        staffing=np.array([1, 1], dtype=np.int64),
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.INFEASIBLE_INSTANCE
    assert len(res.X) == 0


def test_sv71_minimal_instance():
    """SV-71: Minimal instance n=1, m=1, r=1.

    Returns single solution, front size 1.
    """
    inst = WAPInstance(
        id="single_worker_task",
        n=1,
        m=1,
        K=1,
        cost=np.array([15.0], dtype=np.float64),
        capacity=np.array([10.0], dtype=np.float64),
        skills=np.array([[1.0]], dtype=np.float64),
        availability=np.array([[True]]),
        demand=np.array([[0.5]], dtype=np.float64),
        duration=np.array([3.0], dtype=np.float64),
        staffing=np.array([1], dtype=np.int64),
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1
    assert res.feasible[0]
    assert np.array_equal(res.X[0], [[1]])


def test_sv72_zero_range_instance():
    """SV-72: Identical workers, single task (zero range).

    Solver handles without division by zero; >= 1 point.
    """
    inst = WAPInstance(
        id="identical_workers",
        n=2,
        m=1,
        K=1,
        cost=np.array([10.0, 10.0], dtype=np.float64),
        capacity=np.array([10.0, 10.0], dtype=np.float64),
        skills=np.array([[1.0], [1.0]], dtype=np.float64),
        availability=np.array([[True], [True]]),
        demand=np.array([[1.0]], dtype=np.float64),
        duration=np.array([4.0], dtype=np.float64),
        staffing=np.array([1], dtype=np.int64),
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) >= 1
    assert np.all(res.feasible)


def test_sv73_tight_staffing():
    """SV-73: r_j equals available workers (tight staffing).

    All available workers must be assigned.
    """
    inst = WAPInstance(
        id="tight_staffing",
        n=3,
        m=1,
        K=1,
        cost=np.array([10.0, 15.0, 20.0], dtype=np.float64),
        capacity=np.array([10.0, 10.0, 10.0], dtype=np.float64),
        skills=np.ones((3, 1), dtype=np.float64),
        availability=np.ones((3, 1), dtype=bool),
        demand=np.zeros((1, 1), dtype=np.float64),
        duration=np.array([2.0], dtype=np.float64),
        staffing=np.array([3], dtype=np.int64),  # All 3 required
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1
    assert np.array_equal(res.X[0], [[1], [1], [1]])


def test_sv74_zero_demand():
    """SV-74: K=1, all demands 0 (f3 == 0).

    f3 column must be identically 0.
    """
    inst = WAPInstance(
        id="zero_demand",
        n=2,
        m=1,
        K=1,
        cost=np.array([10.0, 20.0], dtype=np.float64),
        capacity=np.array([10.0, 10.0], dtype=np.float64),
        skills=np.ones((2, 1), dtype=np.float64),
        availability=np.ones((2, 1), dtype=bool),
        demand=np.zeros((1, 1), dtype=np.float64),
        duration=np.array([3.0], dtype=np.float64),
        staffing=np.array([1], dtype=np.int64),
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) >= 1
    # Check that f3 is 0
    assert np.allclose(res.F[:, 2], 0.0)


def test_sv75_exact_capacity_boundary():
    """SV-75: Two tasks, one worker, capacity exactly equals duration sum.

    Solution is feasible (f4 == 0).
    """
    inst = WAPInstance(
        id="exact_capacity",
        n=1,
        m=2,
        K=1,
        cost=np.array([10.0], dtype=np.float64),
        capacity=np.array([6.0], dtype=np.float64),  # Exactly 4.0 + 2.0
        skills=np.ones((1, 1), dtype=np.float64),
        availability=np.ones((1, 2), dtype=bool),
        demand=np.zeros((2, 1), dtype=np.float64),
        duration=np.array([4.0, 2.0], dtype=np.float64),
        staffing=np.array([1, 1], dtype=np.int64),
        seed=0,
        config={},
    )
    cfg = load_config()
    solver = CpLexSolver(cfg)
    res = solver.run(inst, budget_s=10.0)

    assert res.status == RunStatus.COMPLETED
    assert len(res.X) == 1
    assert res.feasible[0]
    assert np.isclose(res.F[0, 3], 0.0)


def test_sv36_cp_budget_overshoot_guard():
    """SV-36: Exact solver budget overshoot guard (wall-clock <= budget + 10s)."""
    inst = _make_t0_instance()
    cfg = load_config()
    solver = CpLexSolver(cfg)

    budget = 2.0
    t0 = time.perf_counter()
    res = solver.run(inst, budget_s=budget)
    elapsed = time.perf_counter() - t0

    assert elapsed <= budget + 10.0, f"Overshot budget cap: elapsed {elapsed}s > {budget + 10.0}s"


def test_cp_lex_contract_seed():
    """Contract test: Deterministic solver requires seed=None, raises ConfigError if seed passed."""
    inst = _make_t0_instance()
    cfg = load_config()
    solver = CpLexSolver(cfg)

    with pytest.raises(ConfigError, match="is deterministic; seed must be None"):
        solver.run(inst, budget_s=5.0, seed=42)

