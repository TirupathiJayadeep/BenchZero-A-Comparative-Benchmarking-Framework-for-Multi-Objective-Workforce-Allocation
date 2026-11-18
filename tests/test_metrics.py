"""Tests for Pareto quality indicators and metrics pipeline.

Test IDs: PM-1..PM-13, PM-18, PM-19.
See PARETO_METRICS.md §4–§10 and ACCEPTANCE_CRITERIA.md AC-P6-1, AC-P6-2.
"""

from __future__ import annotations

import numpy as np
import pytest
from pymoo.indicators.hv import HV as PymooHV
from pymoo.indicators.igd_plus import IGDPlus as PymooIGDPlus

from benchzero.config import ExperimentConfig
from benchzero.errors import MetricsError
from benchzero.metrics.compute import (
    RunSummary,
    aggregate_by_instance_solver,
    compute_metrics_table,
)
from benchzero.metrics.epsilon_indicator import eps_plus
from benchzero.metrics.hypervolume import hv_3d, relative_hv
from benchzero.metrics.igd_plus import igd_plus
from benchzero.metrics.normalization import Normalizer
from benchzero.metrics.reference_front import build_reference_front
from benchzero.metrics.spread import spread_3d
from benchzero.pareto.dominance import non_dominated_set


# ---------------------------------------------------------------------------
# Hypervolume tests PM-1 .. PM-8
# ---------------------------------------------------------------------------


def test_pm01_hv_single_point():
    """PM-1: HV of {(0.5, 0.5, 0.5)}, r = 1.1^3 -> 0.216 (+- 1e-12)."""
    r = np.array([1.1, 1.1, 1.1])
    p = np.array([[0.5, 0.5, 0.5]])
    vol = hv_3d(p, r)
    np.testing.assert_allclose(vol, 0.216, atol=1e-12)


def test_pm02_hv_two_points():
    """PM-2: HV of {(0.2, 0.8, 0.5), (0.8, 0.2, 0.5)} -> 0.27 (+- 1e-12)."""
    r = np.array([1.1, 1.1, 1.1])
    pts = np.array([[0.2, 0.8, 0.5], [0.8, 0.2, 0.5]])
    vol = hv_3d(pts, r)
    np.testing.assert_allclose(vol, 0.27, atol=1e-12)


def test_pm03_hv_three_points():
    """PM-3: HV of {(0, 1, 1), (1, 0, 1), (1, 1, 0)} -> 0.031 (+- 1e-12)."""
    r = np.array([1.1, 1.1, 1.1])
    pts = np.array([[0.0, 1.0, 1.0], [1.0, 0.0, 1.0], [1.0, 1.0, 0.0]])
    vol = hv_3d(pts, r)
    np.testing.assert_allclose(vol, 0.031, atol=1e-12)


def test_pm04_hv_point_outside_reference():
    """PM-4: HV of {(1.2, 0.1, 0.1), (0.5, 0.5, 0.5)} (first outside r=1.1^3) -> 0.216."""
    r = np.array([1.1, 1.1, 1.1])
    pts = np.array([[1.2, 0.1, 0.1], [0.5, 0.5, 0.5]])
    vol = hv_3d(pts, r)
    np.testing.assert_allclose(vol, 0.216, atol=1e-12)


def test_pm05_hv_cross_check_pymoo():
    """PM-5: 30 random point sets (seeds 0..29, N=30, uniform [0, 1)^3):
    hv_3d vs pymoo.indicators.hv.HV(ref_point=r) -> |diff| <= 1e-9.
    """
    r = np.array([1.1, 1.1, 1.1])
    pymoo_hv = PymooHV(ref_point=r)

    for s in range(30):
        rng = np.random.default_rng(s)
        pts = rng.uniform(0.0, 1.0, size=(30, 3))
        # Keep non-dominated
        pts_nd = non_dominated_set(pts, unique=True)
        our_vol = hv_3d(pts_nd, r)
        pymoo_vol = float(pymoo_hv(pts_nd))
        np.testing.assert_allclose(our_vol, pymoo_vol, atol=1e-9)


def test_pm06_hv_monte_carlo():
    """PM-6: HV vs Monte-Carlo (200,000 uniform samples in [0, 1.1]^3, fixed seed) for 6-point set -> |diff| <= 0.01."""
    r = np.array([1.1, 1.1, 1.1])
    pts = np.array([
        [0.1, 0.8, 0.5],
        [0.3, 0.4, 0.7],
        [0.5, 0.2, 0.8],
        [0.7, 0.3, 0.4],
        [0.2, 0.6, 0.6],
        [0.8, 0.1, 0.9],
    ])
    exact_vol = hv_3d(pts, r)

    rng = np.random.default_rng(42)
    n_samples = 200_000
    samples = rng.uniform(0.0, 1.1, size=(n_samples, 3))
    # A sample is dominated if any pt in pts has pt <= sample
    # Broadcast: shape (n_samples, len(pts), 3)
    # Check if sample >= pt for all coordinates
    is_dominated = np.any(np.all(samples[:, None, :] >= pts[None, :, :], axis=2), axis=1)
    bounding_box_vol = 1.1 ** 3
    mc_vol = float(np.mean(is_dominated)) * bounding_box_vol

    assert abs(exact_vol - mc_vol) <= 0.01


def test_pm07_hv_monotonicity_properties():
    """PM-7: Adding a dominated point never changes HV; adding a non-dominated point never decreases HV (100 random cases)."""
    r = np.array([1.1, 1.1, 1.1])
    rng = np.random.default_rng(100)

    for _ in range(100):
        pts = rng.uniform(0.1, 0.9, size=(5, 3))
        v_base = hv_3d(pts, r)

        # Dominated point: take existing point and add positive delta
        dominated_pt = pts[0] + rng.uniform(0.01, 0.1, size=3)
        v_dominated = hv_3d(np.vstack([pts, dominated_pt]), r)
        np.testing.assert_allclose(v_base, v_dominated, atol=1e-12)

        # Non-dominated point
        extra_pt = rng.uniform(0.05, 0.95, size=(1, 3))
        v_expanded = hv_3d(np.vstack([pts, extra_pt]), r)
        assert v_expanded >= v_base - 1e-12


def test_pm08_relative_hv_reference_front():
    """PM-8: HV_rel(R) == 1.0 (+- 1e-12)."""
    R_norm = np.array([
        [0.0, 1.0, 0.5],
        [0.5, 0.0, 1.0],
        [1.0, 0.5, 0.0],
    ])
    rel = relative_hv(R_norm, R_norm)
    np.testing.assert_allclose(rel, 1.0, atol=1e-12)


# ---------------------------------------------------------------------------
# IGD+, eps+, Spread tests PM-9 .. PM-13
# ---------------------------------------------------------------------------


def test_pm09_igd_plus_hand_trace():
    """PM-9: IGD+ with R = {(0,.5,.5),(.5,0,.5),(.5,.5,0),(.2,.2,.6)}, A = {(.1,.6,.6),(.6,.1,.6)} -> 0.3386716036."""
    R = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.2, 0.2, 0.6]])
    A = np.array([[0.1, 0.6, 0.6], [0.6, 0.1, 0.6]])
    val = igd_plus(A, R)
    np.testing.assert_allclose(val, 0.3386716036, atol=1e-9)


def test_pm10_eps_plus_hand_trace():
    """PM-10: eps+ for the same R, A -> 0.6 (+- 1e-12)."""
    R = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.2, 0.2, 0.6]])
    A = np.array([[0.1, 0.6, 0.6], [0.6, 0.1, 0.6]])
    val = eps_plus(A, R)
    np.testing.assert_allclose(val, 0.6, atol=1e-12)


def test_pm11_identity_on_reference_front():
    """PM-11: IGD+(R, R) == 0, eps+(R, R) == 0."""
    R = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.2, 0.2, 0.6]])
    assert igd_plus(R, R) == 0.0
    assert eps_plus(R, R) == 0.0


def test_pm12_igd_plus_cross_check_pymoo():
    """PM-12: IGD+ cross-check vs pymoo.indicators.igd_plus.IGDPlus on 20 random cases -> |diff| <= 1e-9."""
    for s in range(20):
        rng = np.random.default_rng(200 + s)
        R = rng.uniform(0.0, 1.0, size=(15, 3))
        R = non_dominated_set(R, unique=True)
        A = rng.uniform(0.0, 1.0, size=(10, 3))
        A = non_dominated_set(A, unique=True)

        our_val = igd_plus(A, R)
        pymoo_igd = PymooIGDPlus(pf=R)
        pymoo_val = float(pymoo_igd(A))
        np.testing.assert_allclose(our_val, pymoo_val, atol=1e-9)


def test_pm13_spread_3d():
    """PM-13: Spread: A = {(0,.5,.5),(.25,.25,.5),(.5,0,.5)}, same R -> 0.5 (+- 1e-12); single-point A -> 1.0."""
    R = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.2, 0.2, 0.6]])
    A = np.array([[0.0, 0.5, 0.5], [0.25, 0.25, 0.5], [0.5, 0.0, 0.5]])
    val = spread_3d(A, R)
    np.testing.assert_allclose(val, 0.5, atol=1e-12)

    single = np.array([[0.1, 0.2, 0.3]])
    assert spread_3d(single, R) == 1.0


# ---------------------------------------------------------------------------
# Empty-set and edge case rules PM-18
# ---------------------------------------------------------------------------


def test_pm18_empty_set_and_status_rules(default_cfg: ExperimentConfig):
    """PM-18: Verify empty-set rules of §8 for every indicator and compute_metrics_table."""
    R = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0]])
    empty = np.empty((0, 3), dtype=np.float64)

    assert hv_3d(empty) == 0.0
    assert relative_hv(empty, R) == 0.0
    assert np.isnan(igd_plus(empty, R))
    assert np.isnan(eps_plus(empty, R))
    assert np.isnan(spread_3d(empty, R))

    # Test through compute_metrics_table with various run types
    valid_summary = RunSummary(
        instance_id="S1",
        solver="greedy_cost",
        family="heuristic",
        seed=None,
        status="COMPLETED",
        feasible_F3=np.array([[10.0, 5.0, 2.0]]),
        n_solutions=1,
        n_feasible=1,
        runtime_wall_s=0.05,
        runtime_cpu_s=0.05,
        evaluations=1,
    )
    empty_feasible_summary = RunSummary(
        instance_id="S1",
        solver="list_balance",
        family="heuristic",
        seed=None,
        status="NO_FEASIBLE_FOUND",
        feasible_F3=empty,
        n_solutions=1,
        n_feasible=0,
        runtime_wall_s=0.04,
        runtime_cpu_s=0.04,
        evaluations=1,
    )
    not_run_summary = RunSummary(
        instance_id="S1",
        solver="milp_eps",
        family="exact",
        seed=None,
        status="NOT_RUN",
        feasible_F3=empty,
        n_solutions=0,
        n_feasible=0,
        runtime_wall_s=0.0,
        runtime_cpu_s=0.0,
        evaluations=None,
        not_run=True,
    )
    error_summary = RunSummary(
        instance_id="S1",
        solver="nsga2",
        family="metaheuristic",
        seed=1,
        status="ERROR",
        feasible_F3=empty,
        n_solutions=0,
        n_feasible=0,
        runtime_wall_s=0.1,
        runtime_cpu_s=0.1,
        evaluations=None,
        error=True,
    )

    summaries = [valid_summary, empty_feasible_summary, not_run_summary, error_summary]
    df = compute_metrics_table(summaries, default_cfg)

    assert len(df) == 4

    # valid run
    r0 = df.iloc[0]
    assert r0["hv_rel"] == 1.0
    assert not r0["not_run"]
    assert not r0["error"]

    # no feasible found run
    r1 = df.iloc[1]
    assert r1["hv_abs_norm"] == 0.0
    assert r1["hv_rel"] == 0.0
    assert np.isnan(r1["igd_plus"])
    assert np.isnan(r1["eps_plus"])
    assert np.isnan(r1["spread"])
    assert r1["runtime_wall_s"] == 0.04

    # not_run record
    r2 = df.iloc[2]
    assert r2["not_run"] is True or r2["not_run"] == 1
    assert np.isnan(r2["runtime_wall_s"])
    assert r2["hv_rel"] == 0.0

    # error record
    r3 = df.iloc[3]
    assert r3["error"] is True or r3["error"] == 1
    assert r3["runtime_wall_s"] == 0.1
    assert r3["hv_rel"] == 0.0

    # Aggregated table check
    agg = aggregate_by_instance_solver(df)
    assert len(agg) == 4
    milp_agg = agg[agg["solver"] == "milp_eps"].iloc[0]
    assert np.isnan(milp_agg["runtime_wall_s"])  # excluded from runtime aggregate


# ---------------------------------------------------------------------------
# Performance test PM-19
# ---------------------------------------------------------------------------


@pytest.mark.slow
def test_pm19_hv_performance_5000_points():
    """PM-19: Performance: HV for 5,000 random points < 5 s."""
    import time
    rng = np.random.default_rng(999)
    pts = rng.uniform(0.0, 1.0, size=(5000, 3))
    r = np.array([1.1, 1.1, 1.1])

    t0 = time.perf_counter()
    vol = hv_3d(pts, r)
    elapsed = time.perf_counter() - t0

    assert vol > 0.0
    assert elapsed < 5.0, f"HV took {elapsed:.2f}s, exceeded 5s limit"

