"""Tests for benchzero.model.feasibility — structural validation and feasibility checks.

Test IDs: U-13, U-14, U-15, U-18, U-19.
See MATHEMATICAL_MODEL.md §4–5 and §10.
"""

import numpy as np
import pytest

from benchzero.errors import StructuralViolationError
from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import (
    check_structure,
    f4_components,
    is_feasible,
    feasibility_report,
)
from benchzero.model.objectives import f4_constraint_violation


def test_u15_structural_errors(t0_instance):
    """U-15: check_structure raises StructuralViolationError on shape, binary or availability errors."""
    inst = t0_instance

    # 1. Wrong shape
    with pytest.raises(StructuralViolationError, match="shape"):
        check_structure(inst, np.zeros((4, 2), dtype=int))

    # 2. Non-binary entries
    X_non_binary = np.array([[1, 2], [1, 0], [0, 0]], dtype=int)
    with pytest.raises(StructuralViolationError, match="non-binary"):
        check_structure(inst, X_non_binary)

    # 3. Availability violation: worker 2 is not available for task 1 (A[2,1] = False)
    X_avail = np.array([[1, 0], [1, 0], [0, 1]], dtype=int)
    with pytest.raises(StructuralViolationError, match="C2 violation"):
        check_structure(inst, X_avail)


def test_u13_lemma1_f4_zero_iff_c1_and_c3_satisfied(tiny_instances):
    """U-13: Lemma 1: f4 <= 1e-9 iff constraints C1 and C3 hold on structurally valid X.

    Tested across 2,000 random matrices for lambda in {0.5, 1.0, 10.0}.
    """
    rng = np.random.default_rng(777)
    mismatches = 0
    total = 0

    lambdas = [0.5, 1.0, 10.0]

    for inst in tiny_instances[:5]:
        for _ in range(400):
            # Generate structurally valid X respecting availability
            X = (rng.random((inst.n, inst.m)) > 0.5) & inst.availability

            # Direct check of C1 and C3
            # C1: loads <= capacity
            loads = X.astype(np.float64) @ inst.duration
            c1_satisfied = bool(np.all(loads <= inst.capacity + 1e-9))

            # C3: staffing <= workers_per_task
            workers = np.sum(X, axis=0)
            c3_satisfied = bool(np.all(workers >= inst.staffing))

            directly_feasible = c1_satisfied and c3_satisfied

            for lam in lambdas:
                U, V = f4_components(inst, X)
                f4 = U + lam * V
                f4_feasible = (f4 <= 1e-9)

                if directly_feasible != f4_feasible:
                    mismatches += 1
                total += 1

    assert total == 5 * 400 * 3  # 6,000 evaluations
    assert mismatches == 0, f"Found {mismatches} mismatches between direct C1/C3 check and f4"


def test_u14_lambda_affects_only_overflow(tiny_instances):
    """U-14: lambda affects only the overflow term: f4(lam=2) - f4(lam=1) == V(X)."""
    rng = np.random.default_rng(888)
    for inst in tiny_instances[:5]:
        for _ in range(20):
            X = (rng.random((inst.n, inst.m)) > 0.5) & inst.availability
            U, V = f4_components(inst, X)
            f4_1 = f4_constraint_violation(inst, X, lam=1.0)
            f4_2 = f4_constraint_violation(inst, X, lam=2.0)
            np.testing.assert_allclose(f4_2 - f4_1, V, atol=1e-12)


def test_u18_feasibility_tolerance():
    """U-18: Numerical tolerance: f4 <= 1e-9 is feasible, > 1e-9 is not."""
    # Construct an instance where load slightly exceeds capacity
    inst = WAPInstance(
        id="TOL_TEST", n=1, m=1, K=1,
        cost=np.array([10.0]),
        capacity=np.array([1.0]),
        skills=np.array([[1.0]]),
        availability=np.array([[True]]),
        demand=np.array([[1.0]]),
        duration=np.array([1.0]),
        staffing=np.array([1]),
    )
    X = np.array([[1]])

    # 1. Exactly feasible: f4 = 0
    assert is_feasible(inst, X, tol=1e-9)

    # 2. Exceeds capacity by 5e-10 -> f4 = 5e-10 <= 1e-9 -> feasible
    inst_sub = WAPInstance(
        id="TOL_SUB", n=1, m=1, K=1,
        cost=np.array([10.0]),
        capacity=np.array([1.0 - 5e-10]),
        skills=np.array([[1.0]]),
        availability=np.array([[True]]),
        demand=np.array([[1.0]]),
        duration=np.array([1.0]),
        staffing=np.array([1]),
    )
    assert is_feasible(inst_sub, X, tol=1e-9)

    # 3. Exceeds capacity by 2e-9 -> f4 = 2e-9 > 1e-9 -> infeasible
    inst_super = WAPInstance(
        id="TOL_SUPER", n=1, m=1, K=1,
        cost=np.array([10.0]),
        capacity=np.array([1.0 - 2e-9]),
        skills=np.array([[1.0]]),
        availability=np.array([[True]]),
        demand=np.array([[1.0]]),
        duration=np.array([1.0]),
        staffing=np.array([1]),
    )
    assert not is_feasible(inst_super, X, tol=1e-9)


def test_u19_feasibility_report_diagnostics(t0_instance):
    """U-19: feasibility_report contains raw U, V, counts, max load; U + lam*V == f4."""
    inst = t0_instance
    X = np.array([[1, 1], [0, 0], [0, 0]], dtype=int)  # Task 0 under-staffed (1 of 2 assigned)
    rep = feasibility_report(inst, X, lam=2.5)

    assert rep["is_feasible"] is False
    assert rep["structural_valid"] is True
    assert rep["U"] == pytest.approx(1.0)  # 1 worker shortfall in raw units (Eq. 5)
    assert rep["V"] == pytest.approx(0.0)
    assert rep["f4"] == pytest.approx(rep["U"] + 2.5 * rep["V"])
    assert rep["n_staffing_violations"] == 1
    assert rep["total_staffing_shortfall"] == pytest.approx(1.0)
    assert rep["n_capacity_violations"] == 0
    assert rep["max_worker_load"] == pytest.approx(6.0)

