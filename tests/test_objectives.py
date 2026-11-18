"""Unit tests for objective functions and feasibility."""

import numpy as np
import pytest
from benchzero.instance.instance import WAPInstance
from benchzero.instance.objectives import (
    f1_total_cost,
    f2_workload_imbalance,
    f3_skill_mismatch,
    f4_constraint_violation,
    evaluate,
    evaluate_batch,
    is_feasible,
    feasibility_report,
)


@pytest.fixture
def tiny_instance() -> WAPInstance:
    """Fixture: 3 workers, 2 tasks, 2 skills."""
    cost = np.array([10.0, 20.0, 15.0])
    capacity = np.array([8.0, 8.0, 5.0])
    skills = np.array([
        [1.0, 0.0],
        [0.0, 1.0],
        [1.0, 1.0],
    ])
    availability = np.array([
        [True, True],
        [True, False],
        [True, True],
    ])
    duration = np.array([4.0, 3.0])
    staffing = np.array([2, 1])
    demand = np.array([
        [1.5, 1.0],
        [1.0, 0.0],
    ])
    return WAPInstance(
        id="TINY",
        n=3,
        m=2,
        K=2,
        cost=cost,
        capacity=capacity,
        skills=skills,
        availability=availability,
        duration=duration,
        staffing=staffing,
        demand=demand,
    )


def test_hand_calculated_solution(tiny_instance):
    # W1 -> T1, T2; W2 -> T1; W3 -> none
    X = np.array([
        [1, 1],
        [1, 0],
        [0, 0],
    ], dtype=int)

    # 1. f1: cost
    # W1: 10 * (4 + 3) = 70
    # W2: 20 * 4 = 80
    # Total = 150.0
    assert f1_total_cost(tiny_instance, X) == pytest.approx(150.0)

    # 2. f2: workload imbalance (std)
    # loads: [7, 4, 0]
    expected_std = float(np.std([7.0, 4.0, 0.0]))
    assert f2_workload_imbalance(tiny_instance, X) == pytest.approx(expected_std)

    # 3. f3: skill mismatch
    # Task 1: supply = [1, 1], demand = [1.5, 1.0] -> shortfall = [0.5, 0.0]
    # Task 2: supply = [1, 0], demand = [1.0, 0.0] -> shortfall = [0.0, 0.0]
    # Total = 0.5
    assert f3_skill_mismatch(tiny_instance, X) == pytest.approx(0.5)

    # 4. f4: violation
    assert f4_constraint_violation(tiny_instance, X) == pytest.approx(0.0)

    # 5. Feasibility
    assert is_feasible(tiny_instance, X) is True

    # 6. Combined evaluate
    F = evaluate(tiny_instance, X)
    assert np.allclose(F, [150.0, expected_std, 0.5, 0.0])


def test_infeasible_violations(tiny_instance):
    # W3 assigned to T1 and T2 -> load = 4 + 3 = 7 > capacity 5 (overflow = 2)
    # T1 staffing shortfall: only W3 assigned (1 of 2 required, shortfall = 1)
    # T2 staffing: W3 assigned (1 of 1 required, shortfall = 0)
    X = np.array([
        [0, 0],
        [0, 0],
        [1, 1],
    ], dtype=int)

    # lambda = 10, overflow = 2, shortfall = 1 -> f4 = 2 + 10*1 = 12.0
    assert f4_constraint_violation(tiny_instance, X) == pytest.approx(12.0)
    assert is_feasible(tiny_instance, X) is False

    report = feasibility_report(tiny_instance, X)
    assert report["is_feasible"] is False
    assert report["total_capacity_overflow"] == pytest.approx(2.0)
    assert report["total_staffing_shortfall"] == pytest.approx(1.0)
    assert report["n_availability_violations"] == 0

    # Availability violation test
    # W2 not available for T2, but assigned
    X_avail = np.array([
        [1, 0],
        [1, 1],  # W2 -> T2 is False in availability
        [0, 0],
    ], dtype=int)
    report_avail = feasibility_report(tiny_instance, X_avail)
    assert report_avail["n_availability_violations"] == 1
    assert is_feasible(tiny_instance, X_avail) is False


def test_batch_evaluate(tiny_instance):
    X1 = np.array([
        [1, 1],
        [1, 0],
        [0, 0],
    ], dtype=int)

    X2 = np.array([
        [0, 0],
        [0, 0],
        [1, 1],
    ], dtype=int)

    X_batch = np.stack([X1, X2], axis=0)  # shape (2, 3, 2)
    F_batch = evaluate_batch(tiny_instance, X_batch)

    F1 = evaluate(tiny_instance, X1)
    F2 = evaluate(tiny_instance, X2)

    assert F_batch.shape == (2, 4)
    assert np.allclose(F_batch[0], F1)
    assert np.allclose(F_batch[1], F2)
