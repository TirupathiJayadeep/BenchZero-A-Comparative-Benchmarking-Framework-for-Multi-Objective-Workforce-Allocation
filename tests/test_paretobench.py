"""Regression checks for the three-objective experiment."""

import numpy as np
import pytest

from benchzero.paretobench import Instance, SOLVERS, WEIGHTS, front, lattice, solve


def test_instance_and_weights():
    model = Instance("S", 1001)
    repeated = Instance("S", 1001)
    np.testing.assert_array_equal(model.gap, repeated.gap)
    assert model.cap.sum() >= 1.25 * model.d.sum()
    assert WEIGHTS.shape == (10, 3)
    assert (WEIGHTS > 0).all()
    np.testing.assert_allclose(WEIGHTS.sum(1), 1)
    assert lattice(8).shape == (45, 3)


def test_final_generator_stream():
    model = Instance("M", 1003)
    assert model.d.sum() == 379
    assert model.cap.max() == 31


def test_objectives_and_excess_hours():
    model = Instance("M", 1003)
    x = np.zeros((1, model.m), dtype=int)
    values, violation = model.evaluate(x)
    np.testing.assert_allclose(
        values[0], [model.cost[:, 0].sum(), model.d.sum(), model.gap[:, 0].sum()]
    )
    assert violation[0] == model.d.sum() - model.cap[0]


@pytest.mark.parametrize("solver", SOLVERS[-3:])
def test_meta_archive_and_budget(solver):
    model = Instance("S", 1001)
    result = solve(model, solver, 500)
    assert result["evaluations"] == 500
    values, violation = model.evaluate(result["x"])
    assert not violation.any()
    assert len(values) == len(front(values)) > 0
    np.testing.assert_array_equal(values, result["values"])
    np.testing.assert_array_equal(result["step10"], values)


def test_weighted_milp_and_local_search():
    model = Instance("S", 1001)
    weight = WEIGHTS[4]
    greedy = model.construct(None, weight / model.scale)
    local = model.local(greedy, weight / model.scale)
    exact, details = model.exact(weight[None], 3)
    assert len(details) == 1
    values, violation = model.evaluate(np.vstack([greedy, local, exact]))
    assert not violation.any()
    scores = values @ (weight / model.scale)
    assert scores[1] <= scores[0] + 1e-10
    if details[0][1] == 0:
        assert scores[2] <= scores[1] + 1e-8
