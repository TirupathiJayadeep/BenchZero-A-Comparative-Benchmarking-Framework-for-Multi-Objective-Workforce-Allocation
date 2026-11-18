"""Tests for benchzero.instance.fingerprint — deterministic instance hashing."""

import json
import pathlib

import numpy as np
import pytest

from benchzero.instance.fingerprint import instance_fingerprint
from benchzero.instance.instance import WAPInstance
from benchzero.instance.generator import generate_instance, generate_all_instances


GOLDEN_PATH = pathlib.Path(__file__).resolve().parent / "golden" / "instance_fingerprints.json"


@pytest.fixture
def tiny_instance() -> WAPInstance:
    """A minimal instance for fingerprint testing."""
    return WAPInstance(
        id="FP_TEST",
        n=3,
        m=2,
        K=2,
        cost=np.array([10.0, 20.0, 15.0]),
        capacity=np.array([8.0, 8.0, 5.0]),
        skills=np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]),
        availability=np.array([[True, True], [True, False], [True, True]]),
        demand=np.array([[1.5, 1.0], [1.0, 0.0]]),
        duration=np.array([4.0, 3.0]),
        staffing=np.array([2, 1]),
        seed=42,
    )


def test_fingerprint_deterministic(tiny_instance):
    """Same instance produces same fingerprint every time."""
    fp1 = instance_fingerprint(tiny_instance)
    fp2 = instance_fingerprint(tiny_instance)
    assert fp1 == fp2
    assert isinstance(fp1, str)
    assert len(fp1) == 64  # SHA-256 hex digest


def test_fingerprint_changes_with_data():
    """Different cost arrays produce different fingerprints."""
    base_kwargs = dict(
        id="DIFF",
        n=3,
        m=2,
        K=2,
        capacity=np.array([8.0, 8.0, 5.0]),
        skills=np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]),
        availability=np.array([[True, True], [True, False], [True, True]]),
        demand=np.array([[1.5, 1.0], [1.0, 0.0]]),
        duration=np.array([4.0, 3.0]),
        staffing=np.array([2, 1]),
        seed=42,
    )
    inst_a = WAPInstance(cost=np.array([10.0, 20.0, 15.0]), **base_kwargs)
    inst_b = WAPInstance(cost=np.array([10.0, 20.0, 15.1]), **base_kwargs)
    assert instance_fingerprint(inst_a) != instance_fingerprint(inst_b)


def test_fingerprint_changes_with_id():
    """Different instance ids produce different fingerprints."""
    kwargs = dict(
        n=3,
        m=2,
        K=2,
        cost=np.array([10.0, 20.0, 15.0]),
        capacity=np.array([8.0, 8.0, 5.0]),
        skills=np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]),
        availability=np.array([[True, True], [True, False], [True, True]]),
        demand=np.array([[1.5, 1.0], [1.0, 0.0]]),
        duration=np.array([4.0, 3.0]),
        staffing=np.array([2, 1]),
        seed=42,
    )
    inst_a = WAPInstance(id="A", **kwargs)
    inst_b = WAPInstance(id="B", **kwargs)
    assert instance_fingerprint(inst_a) != instance_fingerprint(inst_b)


def test_golden_fingerprints_exist():
    """The golden fingerprint file exists and contains 15 entries."""
    assert GOLDEN_PATH.exists(), f"Golden file not found: {GOLDEN_PATH}"
    with open(GOLDEN_PATH, "r") as f:
        golden = json.load(f)
    assert len(golden) == 15
    expected_ids = [
        "S1", "S2", "S3", "S4", "S5",
        "M1", "M2", "M3", "M4", "M5",
        "L1", "L2", "L3", "L4", "L5",
    ]
    assert sorted(golden.keys()) == sorted(expected_ids)


def test_golden_fingerprints_match():
    """Re-generating all 15 instances produces the same fingerprints as the golden file."""
    with open(GOLDEN_PATH, "r") as f:
        golden = json.load(f)

    instances = generate_all_instances()
    for inst in instances:
        fp = instance_fingerprint(inst)
        assert fp == golden[inst.id], (
            f"Fingerprint mismatch for {inst.id}: got {fp}, expected {golden[inst.id]}"
        )


def test_generator_deterministic_fingerprint():
    """Generating the same instance twice produces the same fingerprint."""
    cfg = {
        "id": "FP_DET",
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
    assert instance_fingerprint(inst1) == instance_fingerprint(inst2)

