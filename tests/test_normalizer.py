"""Tests for Normalizer.

Test ID: PM-14.
See PARETO_METRICS.md §2 and §10.
"""

from __future__ import annotations

import numpy as np
import pytest

from benchzero.metrics.normalization import Normalizer


def test_pm14_normalizer_standard_range():
    """PM-14: Normalizer maps R into [0, 1]^4 with min 0 and max 1 per coordinate."""
    R = np.array([
        [10.0, 50.0, 100.0, 0.0],
        [20.0, 30.0, 80.0, 2.0],
        [15.0, 40.0, 90.0, 1.0],
    ])
    norm = Normalizer.from_reference(R)
    R_norm = norm.apply(R)

    assert R_norm.shape == R.shape
    np.testing.assert_allclose(np.min(R_norm, axis=0), [0.0, 0.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(np.max(R_norm, axis=0), [1.0, 1.0, 1.0, 1.0], atol=1e-12)


def test_pm14_normalizer_degenerate_coordinate():
    """PM-14: Degenerate coordinate (range 0) maps to 0.0 without division by zero."""
    R = np.array([
        [5.0, 10.0, 100.0, 0.0],
        [5.0, 20.0, 200.0, 0.0],
        [5.0, 15.0, 150.0, 0.0],
    ])
    norm = Normalizer.from_reference(R)
    assert norm.range[0] == 1.0  # replaced 0 by 1.0 per specification
    assert norm.range[3] == 1.0
    R_norm = norm.apply(R)

    # Degenerate coordinates (0 and 3) must be identically 0.0
    np.testing.assert_allclose(R_norm[:, 0], [0.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(R_norm[:, 3], [0.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(np.min(R_norm[:, 1:3], axis=0), [0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(np.max(R_norm[:, 1:3], axis=0), [1.0, 1.0], atol=1e-12)


def test_normalizer_empty_and_invalid():
    """Normalizer rejects empty reference fronts and applies cleanly to empty sets."""
    with pytest.raises(ValueError, match="empty"):
        Normalizer.from_reference(np.empty((0, 4)))

    with pytest.raises(ValueError, match="shape"):
        Normalizer.from_reference(np.zeros((2, 3)))

    R = np.array([[1.0, 2.0, 3.0, 0.0], [4.0, 5.0, 6.0, 1.0]])
    norm = Normalizer.from_reference(R)
    empty_res = norm.apply(np.empty((0, 4)))
    assert len(empty_res) == 0
    assert empty_res.shape == (0, 4)

