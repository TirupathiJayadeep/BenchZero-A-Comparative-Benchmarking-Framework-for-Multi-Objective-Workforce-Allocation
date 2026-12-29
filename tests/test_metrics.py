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
from benchzero.metrics.hypervolume import hv_3d, hv_4d, relative_hv
from benchzero.metrics.igd_plus import igd_plus
from benchzero.metrics.normalization import Normalizer
from benchzero.metrics.reference_front import build_reference_front
from benchzero.metrics.spread import spread_3d, spread_4d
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
    """PM-8: HV_rel(R) == 1.0 (+- 1e-12) in 4D (and 3D)."""
    R_norm_4 = np.array([
        [0.0, 1.0, 0.5, 0.0],
        [0.5, 0.0, 1.0, 0.0],
        [1.0, 0.5, 0.0, 0.0],
        [0.2, 0.2, 0.2, 0.5],
    ])
    np.testing.assert_allclose(relative_hv(R_norm_4, R_norm_4), 1.0, atol=1e-12)

    R_norm_3 = R_norm_4[:3, :3]
    np.testing.assert_allclose(relative_hv(R_norm_3, R_norm_3), 1.0, atol=1e-12)


def test_pm08b_hv4d_hand_and_cross_check():
    """PM-8b: Genuine 4D HV hand-traces, Monte-Carlo, and pymoo cross-check."""
    r = np.array([1.1, 1.1, 1.1, 1.1])
    # Single point: (0.6)^4 = 0.1296
    p = np.array([[0.5, 0.5, 0.5, 0.5]])
    np.testing.assert_allclose(hv_4d(p, r), 0.1296, atol=1e-12)

    # Point outside reference point contributes zero
    pts_out = np.array([[1.2, 0.1, 0.1, 0.0], [0.5, 0.5, 0.5, 0.5]])
    np.testing.assert_allclose(hv_4d(pts_out, r), 0.1296, atol=1e-12)

    # Disjoint fourth-coordinate slab cross-check against pymoo
    pymoo_hv = PymooHV(ref_point=r)
    for s in range(15):
        rng = np.random.default_rng(1000 + s)
        pts = non_dominated_set(rng.uniform(0.0, 1.0, size=(25, 4)), unique=True)
        np.testing.assert_allclose(hv_4d(pts, r), float(pymoo_hv(pts)), atol=1e-9)

    # Monte Carlo 4D check
    pts6 = np.array([
        [0.1, 0.8, 0.5, 0.0],
        [0.3, 0.4, 0.7, 0.1],
        [0.5, 0.2, 0.8, 0.0],
        [0.7, 0.3, 0.4, 0.2],
        [0.2, 0.6, 0.6, 0.0],
        [0.8, 0.1, 0.9, 0.0],
    ])
    exact_vol = hv_4d(pts6, r)
    rng = np.random.default_rng(42)
    samples = rng.uniform(0.0, 1.1, size=(150_000, 4))
    is_dom = np.any(np.all(samples[:, None, :] >= pts6[None, :, :], axis=2), axis=1)
    mc_vol = float(np.mean(is_dom)) * (1.1 ** 4)
    assert abs(exact_vol - mc_vol) <= 0.01


# ---------------------------------------------------------------------------
# IGD+, eps+, Spread tests PM-9 .. PM-13 (4D)
# ---------------------------------------------------------------------------


def test_pm09_igd_plus_hand_trace():
    """PM-9: 4D IGD+ with R = {(0,.5,.5,0),(.5,0,.5,0),(.5,.5,0,0),(.2,.2,.6,0)}, A = {(.1,.6,.6,0),(.6,.1,.6,0)} -> 0.3386716036."""
    R = np.array([
        [0.0, 0.5, 0.5, 0.0],
        [0.5, 0.0, 0.5, 0.0],
        [0.5, 0.5, 0.0, 0.0],
        [0.2, 0.2, 0.6, 0.0],
    ])
    A = np.array([[0.1, 0.6, 0.6, 0.0], [0.6, 0.1, 0.6, 0.0]])
    val = igd_plus(A, R)
    np.testing.assert_allclose(val, 0.3386716036, atol=1e-9)

    # Positive 4th objective increases IGD+ appropriately
    A_pen = np.array([[0.1, 0.6, 0.6, 0.5], [0.6, 0.1, 0.6, 0.5]])
    assert igd_plus(A_pen, R) > val


def test_pm10_eps_plus_hand_trace():
    """PM-10: 4D eps+ for the same R, A -> 0.6 (+- 1e-12)."""
    R = np.array([
        [0.0, 0.5, 0.5, 0.0],
        [0.5, 0.0, 0.5, 0.0],
        [0.5, 0.5, 0.0, 0.0],
        [0.2, 0.2, 0.6, 0.0],
    ])
    A = np.array([[0.1, 0.6, 0.6, 0.0], [0.6, 0.1, 0.6, 0.0]])
    val = eps_plus(A, R)
    np.testing.assert_allclose(val, 0.6, atol=1e-12)


def test_pm11_identity_on_reference_front():
    """PM-11: IGD+(R, R) == 0, eps+(R, R) == 0 in 4D."""
    R = np.array([
        [0.0, 0.5, 0.5, 0.0],
        [0.5, 0.0, 0.5, 0.0],
        [0.5, 0.5, 0.0, 0.0],
        [0.2, 0.2, 0.6, 0.2],
    ])
    assert igd_plus(R, R) == 0.0
    assert eps_plus(R, R) == 0.0


def test_pm12_igd_plus_cross_check_pymoo():
    """PM-12: 4D IGD+ cross-check vs pymoo.indicators.igd_plus.IGDPlus on 20 random cases -> |diff| <= 1e-9."""
    for s in range(20):
        rng = np.random.default_rng(200 + s)
        R = rng.uniform(0.0, 1.0, size=(15, 4))
        R = non_dominated_set(R, unique=True)
        A = rng.uniform(0.0, 1.0, size=(10, 4))
        A = non_dominated_set(A, unique=True)

        our_val = igd_plus(A, R)
        pymoo_igd = PymooIGDPlus(pf=R)
        pymoo_val = float(pymoo_igd(A))
        np.testing.assert_allclose(our_val, pymoo_val, atol=1e-9)


def test_pm13_spread_4d_and_3d():
    """PM-13: Spread in 4D and legacy 3D: uniform front -> 0.5; single-point A -> 1.0."""
    R3 = np.array([[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.2, 0.2, 0.6]])
    A3 = np.array([[0.0, 0.5, 0.5], [0.25, 0.25, 0.5], [0.5, 0.0, 0.5]])
    np.testing.assert_allclose(spread_3d(A3, R3), 0.5, atol=1e-12)
    assert spread_3d(np.array([[0.1, 0.2, 0.3]]), R3) == 1.0

    R4 = np.hstack([R3, np.zeros((len(R3), 1))])
    A4 = np.hstack([A3, np.zeros((len(A3), 1))])
    np.testing.assert_allclose(spread_4d(A4, R4), 0.5, atol=1e-12)
    assert spread_4d(np.array([[0.1, 0.2, 0.3, 0.0]]), R4) == 1.0


# ---------------------------------------------------------------------------
# Empty-set, fallback penalized front, and status rules PM-18
# ---------------------------------------------------------------------------


def test_pm18_empty_set_and_status_rules(default_cfg: ExperimentConfig):
    """PM-18: Verify empty-set, 4D penalized fallback, and status rules for compute_metrics_table."""
    R = np.array([
        [0.0, 0.5, 0.5, 0.0],
        [0.5, 0.0, 0.5, 0.0],
        [0.5, 0.5, 0.0, 0.0],
    ])
    empty = np.empty((0, 4), dtype=np.float64)

    assert hv_4d(empty) == 0.0
    assert relative_hv(empty, R) == 0.0
    assert np.isnan(igd_plus(empty, R))
    assert np.isnan(eps_plus(empty, R))
    assert np.isnan(spread_4d(empty, R))

    # Test through compute_metrics_table with various run types
    valid_summary = RunSummary(
        instance_id="S1",
        solver="greedy_cost",
        family="heuristic",
        seed=None,
        status="COMPLETED",
        F4=np.array([[10.0, 5.0, 2.0, 0.0]]),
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
        F4=empty,
        n_solutions=1,
        n_feasible=0,
        runtime_wall_s=0.04,
        runtime_cpu_s=0.04,
        evaluations=1,
    )
    fallback_penalized_summary = RunSummary(
        instance_id="S1",
        solver="saga",
        family="metaheuristic",
        seed=1,
        status="NO_FEASIBLE_FOUND",
        F4=np.array([[10.0, 5.0, 2.0, 3.0]]),
        n_solutions=1,
        n_feasible=0,
        runtime_wall_s=0.08,
        runtime_cpu_s=0.08,
        evaluations=50,
    )
    not_run_summary = RunSummary(
        instance_id="S1",
        solver="milp_eps",
        family="exact",
        seed=None,
        status="NOT_RUN",
        F4=empty,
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
        F4=empty,
        n_solutions=0,
        n_feasible=0,
        runtime_wall_s=0.1,
        runtime_cpu_s=0.1,
        evaluations=None,
        error=True,
    )

    summaries = [
        valid_summary,
        empty_feasible_summary,
        fallback_penalized_summary,
        not_run_summary,
        error_summary,
    ]
    df = compute_metrics_table(summaries, default_cfg)

    assert len(df) == 5

    # valid run
    r0 = df.iloc[0]
    assert r0["hv_rel"] > 0.0
    assert not r0["not_run"]
    assert not r0["error"]

    # empty front run
    r1 = df.iloc[1]
    assert r1["hv_abs_norm"] == 0.0
    assert r1["hv_rel"] == 0.0
    assert np.isnan(r1["igd_plus"])
    assert np.isnan(r1["eps_plus"])
    assert np.isnan(r1["spread"])
    assert r1["runtime_wall_s"] == 0.04

    # penalized f4 > 0 fallback run enters 4D Pareto evaluation with feasibility_rate=0
    r2 = df.iloc[2]
    assert r2["feasibility_rate"] == 0.0
    assert r2["front_size"] == 1
    assert np.isfinite(r2["igd_plus"])
    assert r2["hv_rel"] < r0["hv_rel"]

    # not_run record must be treated as missing (NaN), not measured 0.0
    r3 = df.iloc[3]
    assert r3["not_run"] is True or r3["not_run"] == 1
    assert np.isnan(r3["runtime_wall_s"])
    assert np.isnan(r3["runtime_cpu_s"])
    assert np.isnan(r3["hv_rel"])
    assert np.isnan(r3["hv_abs_norm"])
    assert np.isnan(r3["feasibility_rate"])

    # error record
    r4 = df.iloc[4]
    assert r4["error"] is True or r4["error"] == 1
    assert r4["runtime_wall_s"] == 0.1
    assert r4["hv_rel"] == 0.0

    # Aggregated table check
    agg = aggregate_by_instance_solver(df)
    assert len(agg) == 5
    milp_agg = agg[agg["solver"] == "milp_eps"].iloc[0]
    assert np.isnan(milp_agg["runtime_wall_s"])  # excluded from runtime aggregate
    assert np.isnan(milp_agg["hv_rel"])
    assert np.isnan(milp_agg["feasibility_rate"])


# ---------------------------------------------------------------------------
# Performance test PM-19 (4D)
# ---------------------------------------------------------------------------


@pytest.mark.slow
def test_pm19_hv_performance_5000_points():
    """PM-19: Performance: 4D HV for 5,000 random points < 5 s."""
    import time
    rng = np.random.default_rng(999)
    pts = rng.uniform(0.0, 1.0, size=(5000, 4))
    r = np.array([1.1, 1.1, 1.1, 1.1])

    t0 = time.perf_counter()
    vol = hv_4d(pts, r)
    elapsed = time.perf_counter() - t0

    assert vol > 0.0
    assert elapsed < 5.0, f"4D HV took {elapsed:.2f}s, exceeded 5s limit"

