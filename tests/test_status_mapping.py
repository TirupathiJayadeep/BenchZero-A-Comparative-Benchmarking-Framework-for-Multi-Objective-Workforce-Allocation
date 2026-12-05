"""Tests for solver status mapping and precedence rules.

Test IDs: SV-60, SV-62.
See ALGORITHM_DESIGN.md §6.2, §6.3 and TESTING_STRATEGY.md §4.7.
"""

from __future__ import annotations

import types
import pytest

from benchzero.solvers.base import PointStatus, RunStatus, derive_run_status
from benchzero.solvers.exact.milp_eps import map_scip_status, map_scipy_status


def test_sv60_scip_status_mapping():
    """SV-60b: PySCIPOpt status mapping rules."""
    class _FakeScip:
        def __init__(self, st, nsols=1, gap=0.0):
            self._st, self._nsols, self._gap = st, nsols, gap
        def getStatus(self): return self._st
        def getNSols(self): return self._nsols
        def getGap(self): return self._gap

    assert map_scip_status(_FakeScip("optimal", 1, 1e-9), 1e-6) == (PointStatus.OPTIMAL, "optimal")
    assert map_scip_status(_FakeScip("gaplimit", 1, 2e-7), 1e-6) == (PointStatus.OPTIMAL, "optimal")
    assert map_scip_status(_FakeScip("optimal", 1, 1e-2), 1e-6) == (PointStatus.FEASIBLE, "mip_gap_incumbent")
    assert map_scip_status(_FakeScip("timelimit", 1), 1e-6) == (PointStatus.FEASIBLE, "time_limit")
    assert map_scip_status(_FakeScip("timelimit", 0), 1e-6) == (PointStatus.TIME_LIMIT, "time_limit")
    assert map_scip_status(_FakeScip("infeasible", 0), 1e-6) == (PointStatus.INFEASIBLE, "infeasible")
    assert map_scip_status(_FakeScip("unknown", 0), 1e-6) == (PointStatus.UNKNOWN, "unknown")


def test_sv60_scipy_milp_status_mapping():
    """SV-60: scipy milp status mapping rules:
    (0, gap 1e-9) -> OPTIMAL
    (0, gap 1e-3) -> FEASIBLE
    (1, x) -> FEASIBLE
    (1, None) -> TIME_LIMIT
    2 -> INFEASIBLE
    3 -> MODEL_INVALID
    4 -> UNKNOWN
    (0, gap None, success True) -> OPTIMAL
    """
    # 1. status 0, gap <= 1e-6
    res = types.SimpleNamespace(status=0, mip_gap=1e-9, success=True, x=[1])
    st, _ = map_scipy_status(res)
    assert st == PointStatus.OPTIMAL

    # 2. status 0, gap > 1e-6
    res = types.SimpleNamespace(status=0, mip_gap=1e-3, success=True, x=[1])
    st, _ = map_scipy_status(res)
    assert st == PointStatus.FEASIBLE

    # 3. status 0, gap is None, success is True
    res = types.SimpleNamespace(status=0, mip_gap=None, success=True, x=[1])
    st, _ = map_scipy_status(res)
    assert st == PointStatus.OPTIMAL

    # 4. status 1, incumbent x present
    res = types.SimpleNamespace(status=1, x=[1])
    st, term = map_scipy_status(res)
    assert st == PointStatus.FEASIBLE
    assert term == "time_limit"

    # 5. status 1, no x
    res = types.SimpleNamespace(status=1, x=None)
    st, term = map_scipy_status(res)
    assert st == PointStatus.TIME_LIMIT
    assert term == "time_limit"

    # 6. status 2: INFEASIBLE
    res = types.SimpleNamespace(status=2)
    st, _ = map_scipy_status(res)
    assert st == PointStatus.INFEASIBLE

    # 7. status 3: MODEL_INVALID
    res = types.SimpleNamespace(status=3)
    st, _ = map_scipy_status(res)
    assert st == PointStatus.MODEL_INVALID

    # 8. status 4: UNKNOWN
    res = types.SimpleNamespace(status=4)
    st, _ = map_scipy_status(res)
    assert st == PointStatus.UNKNOWN


def test_sv62_exact_run_status_derivation():
    """SV-62: Run-level status derivation precedence for exact solvers."""
    # INFEASIBLE_INSTANCE if backend proved instance infeasible
    st = derive_run_status(is_proven_infeasible=True)
    assert st == RunStatus.INFEASIBLE_INSTANCE

    # TIME_LIMIT if stopped by limit even if 0 feasible solutions found
    st = derive_run_status(stopped_by_limit=True, n_feasible=0)
    assert st == RunStatus.TIME_LIMIT

    # NO_FEASIBLE_FOUND if all attempted and n_feasible == 0
    st = derive_run_status(stopped_by_limit=False, n_feasible=0)
    assert st == RunStatus.NO_FEASIBLE_FOUND

    # COMPLETED if solutions found
    st = derive_run_status(stopped_by_limit=False, n_feasible=3)
    assert st == RunStatus.COMPLETED

