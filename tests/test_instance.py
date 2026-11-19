"""Tests for benchzero.instance.instance — WAPInstance data model and validation.

Test IDs: U-01, U-02, U-03, U-06, U-08, U-25.
"""

import numpy as np
import pytest

from benchzero.errors import InstanceValidationError
from benchzero.instance.generator import generate_all_instances
from benchzero.instance.instance import WAPInstance


def test_u01_validate_accepts_all_15_instances():
    """U-01: validate() accepts all 15 benchmark instances without error."""
    instances = generate_all_instances()
    assert len(instances) == 15
    for inst in instances:
        # validate() is called in post_init and can also be called explicitly
        inst.validate()


def test_u02_validate_rejects_invalid_instances(t0_instance):
    """U-02: validate() rejects NaN, negative cost, zero duration, staffing 0, negative skill, shape mismatch, under-available."""
    base = t0_instance

    # Negative cost
    with pytest.raises(InstanceValidationError, match="cost"):
        WAPInstance(
            id="NEG_COST", n=base.n, m=base.m, K=base.K,
            cost=np.array([-10.0, 20.0, 30.0]),
            capacity=base.capacity.copy(), skills=base.skills.copy(),
            availability=base.availability.copy(), demand=base.demand.copy(),
            duration=base.duration.copy(), staffing=base.staffing.copy(),
        )

    # Zero duration
    with pytest.raises(InstanceValidationError, match="duration"):
        WAPInstance(
            id="ZERO_DUR", n=base.n, m=base.m, K=base.K,
            cost=base.cost.copy(), capacity=base.capacity.copy(),
            skills=base.skills.copy(), availability=base.availability.copy(),
            demand=base.demand.copy(), duration=np.array([0.0, 2.0]),
            staffing=base.staffing.copy(),
        )

    # Staffing 0
    with pytest.raises(InstanceValidationError, match="staffing"):
        WAPInstance(
            id="ZERO_STAFF", n=base.n, m=base.m, K=base.K,
            cost=base.cost.copy(), capacity=base.capacity.copy(),
            skills=base.skills.copy(), availability=base.availability.copy(),
            demand=base.demand.copy(), duration=base.duration.copy(),
            staffing=np.array([0, 1]),
        )

    # Negative skill
    with pytest.raises(InstanceValidationError, match="skills"):
        bad_skills = base.skills.copy()
        bad_skills[0, 0] = -0.5
        WAPInstance(
            id="NEG_SKILL", n=base.n, m=base.m, K=base.K,
            cost=base.cost.copy(), capacity=base.capacity.copy(),
            skills=bad_skills, availability=base.availability.copy(),
            demand=base.demand.copy(), duration=base.duration.copy(),
            staffing=base.staffing.copy(),
        )

    # NaN in demand
    with pytest.raises(InstanceValidationError, match="demand"):
        bad_demand = base.demand.copy()
        bad_demand[0, 0] = np.nan
        WAPInstance(
            id="NAN_DEMAND", n=base.n, m=base.m, K=base.K,
            cost=base.cost.copy(), capacity=base.capacity.copy(),
            skills=base.skills.copy(), availability=base.availability.copy(),
            demand=bad_demand, duration=base.duration.copy(),
            staffing=base.staffing.copy(),
        )

    # Shape mismatch
    with pytest.raises(InstanceValidationError, match="cost shape"):
        WAPInstance(
            id="SHAPE_ERR", n=base.n, m=base.m, K=base.K,
            cost=np.array([10.0, 20.0]),  # shape (2,) instead of (3,)
            capacity=base.capacity.copy(), skills=base.skills.copy(),
            availability=base.availability.copy(), demand=base.demand.copy(),
            duration=base.duration.copy(), staffing=base.staffing.copy(),
        )

    # Under-available (staffing > available workers for a task)
    with pytest.raises(InstanceValidationError, match="exceeds available"):
        bad_avail = np.zeros((3, 2), dtype=bool)
        bad_avail[0, 0] = True  # only 1 worker available for task 0, but staffing requirement is 2
        WAPInstance(
            id="UNDER_AVAIL", n=base.n, m=base.m, K=base.K,
            cost=base.cost.copy(), capacity=base.capacity.copy(),
            skills=base.skills.copy(), availability=bad_avail,
            demand=base.demand.copy(), duration=base.duration.copy(),
            staffing=base.staffing.copy(),
        )


def test_u03_arrays_are_read_only(t0_instance):
    """U-03: Arrays are read-only; mutation raises ValueError."""
    inst = t0_instance
    with pytest.raises(ValueError, match="read-only"):
        inst.cost[0] = 999.0

    with pytest.raises(ValueError, match="read-only"):
        inst.capacity[0] = 999.0

    with pytest.raises(ValueError, match="read-only"):
        inst.skills[0, 0] = 999.0

    with pytest.raises(ValueError, match="read-only"):
        inst.availability[0, 0] = False

    with pytest.raises(ValueError, match="read-only"):
        inst.demand[0, 0] = 999.0

    with pytest.raises(ValueError, match="read-only"):
        inst.duration[0] = 999.0

    with pytest.raises(ValueError, match="read-only"):
        inst.staffing[0] = 999


def test_u06_regime_property():
    """U-06: Regime property: n <= 50 -> small, 51..200 -> medium, > 200 -> large."""
    def make_dummy(n: int) -> WAPInstance:
        return WAPInstance(
            id=f"TEST_{n}",
            n=n,
            m=1,
            K=1,
            cost=np.ones(n),
            capacity=np.ones(n) * 10,
            skills=np.ones((n, 1)),
            availability=np.ones((n, 1), dtype=bool),
            demand=np.ones((1, 1)),
            duration=np.ones(1),
            staffing=np.ones(1, dtype=int),
        )

    assert make_dummy(10).regime == "small"
    assert make_dummy(50).regime == "small"
    assert make_dummy(51).regime == "medium"
    assert make_dummy(200).regime == "medium"
    assert make_dummy(201).regime == "large"
    assert make_dummy(500).regime == "large"


def test_u08_instance_equality_identity(t0_instance):
    """U-08: Instance equality is identity-based (no array-comparison ambiguity)."""
    inst = t0_instance
    assert inst == inst
    # Different instance object with same data should not raise "The truth value of an array is ambiguous"
    inst2 = WAPInstance(
        id=inst.id, n=inst.n, m=inst.m, K=inst.K,
        cost=inst.cost.copy(), capacity=inst.capacity.copy(),
        skills=inst.skills.copy(), availability=inst.availability.copy(),
        demand=inst.demand.copy(), duration=inst.duration.copy(),
        staffing=inst.staffing.copy(),
    )
    # eq=False means identity comparison (a is b)
    assert inst != inst2


def test_u25_skill_values_capacities_not_percentages(t0_instance):
    """U-25 (D1): validate() accepts s_ik > 1.0 (skills are additive capacities)."""
    base = t0_instance
    high_skills = base.skills.copy()
    high_skills[0, 0] = 2.5  # > 1.0
    inst = WAPInstance(
        id="HIGH_SKILL", n=base.n, m=base.m, K=base.K,
        cost=base.cost.copy(), capacity=base.capacity.copy(),
        skills=high_skills, availability=base.availability.copy(),
        demand=base.demand.copy(), duration=base.duration.copy(),
        staffing=base.staffing.copy(),
    )
    assert inst.skills[0, 0] == 2.5

