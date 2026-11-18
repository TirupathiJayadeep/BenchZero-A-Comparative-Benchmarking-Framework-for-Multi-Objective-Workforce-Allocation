"""Brute-force Pareto front validation on a small instance.

Enumerates all 2^(n*m) binary assignment matrices for a tiny instance,
filters for feasible solutions, and computes the ground-truth Pareto front.
Validates non_dominated_filter() against this exact ground truth.
"""

import itertools
import numpy as np
import pytest

from benchzero.instance.instance import WAPInstance
from benchzero.instance.objectives import evaluate, is_feasible
from benchzero.instance.pareto import non_dominated_filter, dominates


@pytest.fixture
def tiny_bruteforce_instance() -> WAPInstance:
    """Instance with n=4 workers, m=3 tasks (2^12 = 4096 candidates)."""
    cost = np.array([12.0, 18.0, 15.0, 22.0])
    capacity = np.array([8.0, 8.0, 10.0, 10.0])
    skills = np.array([
        [1.0, 0.5],
        [0.5, 1.0],
        [1.0, 1.0],
        [0.0, 1.0],
    ])
    availability = np.array([
        [True, True, True],
        [True, False, True],
        [True, True, False],
        [False, True, True],
    ])
    duration = np.array([4.0, 3.0, 5.0])
    staffing = np.array([1, 1, 1])  # 1 worker per task
    demand = np.array([
        [1.0, 0.5],
        [0.5, 1.0],
        [0.5, 0.5],
    ])
    return WAPInstance(
        id="BF_TINY",
        n=4,
        m=3,
        K=2,
        cost=cost,
        capacity=capacity,
        skills=skills,
        availability=availability,
        duration=duration,
        staffing=staffing,
        demand=demand,
    )


def test_bruteforce_enumeration_and_pareto(tiny_bruteforce_instance):
    inst = tiny_bruteforce_instance
    n, m = inst.n, inst.m

    feasible_solutions = []
    feasible_objectives = []

    # Enumerate all 2^12 = 4096 assignments (skip structurally invalid ones violating C2 availability)
    for bits in itertools.product([0, 1], repeat=n * m):
        X = np.array(bits, dtype=int).reshape((n, m))
        if np.any(X[~inst.availability] > 0):
            continue  # Availability violation (C2) is structural, not a candidate solution
        if is_feasible(inst, X):
            F = evaluate(inst, X)
            feasible_solutions.append(X)
            # Indicator space uses (f1, f2, f3)
            feasible_objectives.append(F[:3])

    assert len(feasible_solutions) > 0, "Instance must have feasible solutions"
    print(f"Total feasible solutions found: {len(feasible_solutions)} / {2**(n*m)}")

    F_feasible = np.array(feasible_objectives)
    front_indices = non_dominated_filter(F_feasible)
    front = F_feasible[front_indices]

    # Verification 1: Front has points
    assert len(front) >= 1

    # Verification 2: Every point on front is mutually non-dominated
    for i in range(len(front)):
        for j in range(len(front)):
            if i != j:
                assert not dominates(front[j], front[i]), (
                    f"Front point {j} dominates front point {i}"
                )

    # Verification 3: Every feasible point NOT on front is dominated by at least one point on front
    front_set = set(np.where(front_indices)[0])
    for idx, f_cand in enumerate(F_feasible):
        if idx not in front_set:
            # Must be dominated by or identical to at least one point in front
            dominated_by_front = any(
                dominates(f_front, f_cand) or np.allclose(f_cand, f_front)
                for f_front in front
            )
            assert dominated_by_front, f"Feasible point {idx} should be dominated by front"
