"""Unit tests for the WAP instance generator and the 15 benchmark instances."""

import pytest
import numpy as np
from benchzero.config import load_config
from benchzero.instance.generator import generate_instance, generate_all_instances
from benchzero.instance.objectives import is_feasible, f4_constraint_violation


def test_generator_deterministic():
    """Generating the same instance twice with the same seed yields identical arrays."""
    cfg = {
        "id": "TEST_DET",
        "n": 10,
        "m": 3,
        "K": 5,
        "sigma_skill": 0.3,
        "sigma_demand": 0.2,
        "rho_avail": 0.9,
        "seed": 42,
    }
    inst1 = generate_instance(cfg)
    inst2 = generate_instance(cfg)

    assert inst1.id == inst2.id
    assert np.array_equal(inst1.cost, inst2.cost)
    assert np.array_equal(inst1.capacity, inst2.capacity)
    assert np.array_equal(inst1.skills, inst2.skills)
    assert np.array_equal(inst1.availability, inst2.availability)
    assert np.array_equal(inst1.demand, inst2.demand)
    assert np.array_equal(inst1.duration, inst2.duration)
    assert np.array_equal(inst1.staffing, inst2.staffing)


def test_generate_all_15_instances():
    """All 15 benchmark instances (S1-S5, M1-M5, L1-L5) can be generated without error."""
    instances = generate_all_instances()
    assert len(instances) == 15

    expected_ids = [
        "S1", "S2", "S3", "S4", "S5",
        "M1", "M2", "M3", "M4", "M5",
        "L1", "L2", "L3", "L4", "L5",
    ]
    actual_ids = [inst.id for inst in instances]
    assert actual_ids == expected_ids

    for inst in instances:
        # Shapes check
        assert inst.cost.shape == (inst.n,)
        assert inst.capacity.shape == (inst.n,)
        assert inst.skills.shape == (inst.n, inst.K)
        assert inst.availability.shape == (inst.n, inst.m)
        assert inst.demand.shape == (inst.m, inst.K)
        assert inst.duration.shape == (inst.m,)
        assert inst.staffing.shape == (inst.m,)

        # Positive properties
        assert np.all(inst.cost > 0)
        assert np.all(inst.capacity > 0)
        assert np.all(inst.duration > 0)
        assert np.all(inst.staffing >= 1)
        # Total capacity across all available workers should comfortably exceed total duration needed
        assert inst.capacity.sum() >= np.sum(inst.duration * inst.staffing)
