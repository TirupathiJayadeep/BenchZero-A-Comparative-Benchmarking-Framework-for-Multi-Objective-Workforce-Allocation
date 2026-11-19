"""Tests for safe integer quantization (quantize.py).

Implements requirements:
- U-20: Ceil/floor/nearest quantization rules and example values.
- U-21: Quantization safety (quantized-feasible => original-feasible).
- U-22: Integer variance identity V' = n^2 * var(L, ddof=0).
"""

import numpy as np
import pytest

from benchzero.instance.instance import WAPInstance
from benchzero.model.feasibility import is_feasible
from benchzero.solvers.exact.quantize import (
    compute_quantized_objectives,
    is_quantized_feasible,
    quantize_instance,
)


def _make_tiny_instance(
    n: int = 3,
    m: int = 2,
    K: int = 2,
    seed: int = 42,
    durations: np.ndarray | None = None,
    capacities: np.ndarray | None = None,
) -> WAPInstance:
    """Helper to construct a small valid WAPInstance."""
    rng = np.random.default_rng(seed)
    dur = (
        durations
        if durations is not None
        else rng.uniform(1.0, 5.0, size=m)
    )
    cap = (
        capacities
        if capacities is not None
        else rng.uniform(5.0, 15.0, size=n)
    )
    cost = rng.uniform(10.0, 50.0, size=n)
    skills = rng.uniform(0.1, 1.0, size=(n, K))
    demand = rng.uniform(0.1, 0.8, size=(m, K))
    staffing = np.ones(m, dtype=np.int64)
    availability = np.ones((n, m), dtype=bool)

    return WAPInstance(
        id="tiny_test",
        n=n,
        m=m,
        K=K,
        cost=cost,
        capacity=cap,
        skills=skills,
        availability=availability,
        demand=demand,
        duration=dur,
        staffing=staffing,
        seed=seed,
        config={},
    )


def test_u20_quantization_rules():
    """U-20: Test specific quantization rules and specified examples.

    Rules:
    - duration: ceil(100 * h - 1e-9) -> example: 3.456 -> 346
    - capacity: floor(100 * c + 1e-9) -> example: 17.999 -> 1799
    - integer values: 4.0 -> 400, 8.0 -> 800
    """
    inst = _make_tiny_instance(
        durations=np.array([3.456, 4.0], dtype=np.float64),
        capacities=np.array([17.999, 8.0, 12.34], dtype=np.float64),
    )
    q = quantize_instance(inst)

    # Check exact specified values
    assert q.h_prime[0] == 346
    assert q.h_prime[1] == 400
    assert q.c_prime[0] == 1799
    assert q.c_prime[1] == 800
    assert q.c_prime[2] == 1234

    # Check metadata errors
    assert "duration" in q.max_abs_rounding_error
    assert "capacity" in q.max_abs_rounding_error
    assert "cost" in q.max_abs_rounding_error
    assert "skills" in q.max_abs_rounding_error
    assert "demands" in q.max_abs_rounding_error

    # Errors must be strictly positive and bounded
    assert 0.0 <= q.max_abs_rounding_error["duration"] <= 0.01
    assert 0.0 <= q.max_abs_rounding_error["capacity"] <= 0.01
    assert 0.0 <= q.max_abs_rounding_error["skills"] <= 0.001
    assert 0.0 <= q.max_abs_rounding_error["demands"] <= 0.001


def test_u21_quantization_safety_random():
    """U-21: Quantization safety on 1,000 random X on tiny instances.

    quantized-feasible => original-feasible with 0 violations.
    """
    rng = np.random.default_rng(12345)
    violations = 0
    quantized_feasible_count = 0

    for trial in range(20):
        inst = _make_tiny_instance(
            n=3, m=3, K=2, seed=trial + 100
        )
        q = quantize_instance(inst)

        # Generate 50 random binary matrices per instance (total 1000)
        for _ in range(50):
            X = rng.integers(0, 2, size=(inst.n, inst.m))
            q_feas = is_quantized_feasible(q, X)
            if q_feas:
                quantized_feasible_count += 1
                # Must be feasible under true continuous model
                orig_feas = is_feasible(inst, X)
                if not orig_feas:
                    violations += 1

    assert quantized_feasible_count > 0, "Should have tested some feasible matrices"
    assert violations == 0, f"Found {violations} safety violations: quantized-feasible but original-infeasible"


def test_u22_variance_identity():
    """U-22: Variance identity for random integer load vectors.

    V' = n * sum(L_i^2) - (sum L_i)^2 equals n^2 * np.var(L, ddof=0).
    """
    rng = np.random.default_rng(999)

    for n in [2, 3, 5, 10, 50]:
        for _ in range(20):
            # Integer loads in centi-hours
            loads = rng.integers(0, 5000, size=n, dtype=np.int64)

            # Quantized variance definition
            sum_sq = int(np.sum(loads.astype(object) ** 2))
            sum_l = int(np.sum(loads))
            v_prime = n * sum_sq - sum_l**2

            # True population variance scaled by n^2
            true_var = float(np.var(loads, ddof=0))
            expected_v = round(n**2 * true_var)

            assert v_prime == expected_v, f"Failed for n={n}, loads={loads}: {v_prime} != {expected_v}"

