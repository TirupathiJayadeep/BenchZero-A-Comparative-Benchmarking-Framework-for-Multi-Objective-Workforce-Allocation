"""Unit tests for the WAP instance generator (U-04, U-05, U-07)."""

import json
import pathlib
import pytest
import numpy as np

from benchzero.errors import InstanceGenerationError
from benchzero.instance.generator import generate_instance, generate_all_instances
from benchzero.instance.fingerprint import instance_fingerprint

GOLDEN_PATH = pathlib.Path(__file__).resolve().parent / "golden" / "instance_fingerprints.json"


def test_u05_generator_deterministic():
    """U-05: Generating the same instance twice with the same seed yields identical arrays."""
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


def test_u04_golden_fingerprints_match():
    """U-04: All 15 generated instances match tests/golden/instance_fingerprints.json."""
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        golden = json.load(f)

    instances = generate_all_instances()
    assert len(instances) == 15

    for inst in instances:
        fp = instance_fingerprint(inst)
        assert fp == golden[inst.id], (
            f"Fingerprint mismatch for {inst.id}: got {fp}, expected {golden[inst.id]}"
        )


def test_u07_generator_failure_path_raises_instance_generation_error():
    """U-07: Config with rho_avail = 0.0 raises InstanceGenerationError."""
    cfg = {
        "id": "UNFEASIBLE_ZERO_AVAIL",
        "n": 10,
        "m": 5,
        "K": 3,
        "sigma_skill": 0.5,
        "sigma_demand": 0.5,
        "rho_avail": 0.0,
        "seed": 42,
    }
    with pytest.raises(InstanceGenerationError, match="no feasible assignment found"):
        generate_instance(cfg)
