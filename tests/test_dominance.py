"""Tests for benchzero.pareto.dominance — Pareto operations.

Test IDs: PM-15, PM-16, U-30..U-33.
"""

import numpy as np
import pytest

from benchzero.pareto.dominance import (
    dominates,
    non_dominated_mask,
    non_dominated_set,
    union,
    dedupe,
)


# ═══════════════════════════════════════════════════════════════════════════════
# U-30: dominates()
# ═══════════════════════════════════════════════════════════════════════════════

class TestDominates:
    """U-30: Pairwise dominance tests."""

    def test_strictly_better_in_all(self):
        assert dominates(np.array([1.0, 2.0, 3.0]), np.array([2.0, 3.0, 4.0]))

    def test_better_in_some_equal_in_rest(self):
        assert dominates(np.array([1.0, 2.0, 3.0]), np.array([1.0, 3.0, 3.0]))

    def test_identical_does_not_dominate(self):
        a = np.array([1.0, 2.0, 3.0])
        assert not dominates(a, a.copy())

    def test_worse_in_one_does_not_dominate(self):
        assert not dominates(np.array([1.0, 4.0, 3.0]), np.array([2.0, 3.0, 4.0]))

    def test_incomparable(self):
        a = np.array([1.0, 3.0])
        b = np.array([2.0, 1.0])
        assert not dominates(a, b)
        assert not dominates(b, a)

    def test_2d(self):
        assert dominates(np.array([0.0, 0.0]), np.array([1.0, 1.0]))
        assert not dominates(np.array([1.0, 1.0]), np.array([0.0, 0.0]))

    def test_single_objective(self):
        assert dominates(np.array([1.0]), np.array([2.0]))
        assert not dominates(np.array([2.0]), np.array([1.0]))
        assert not dominates(np.array([1.0]), np.array([1.0]))


# ═══════════════════════════════════════════════════════════════════════════════
# U-31, PM-15: non_dominated_mask()
# ═══════════════════════════════════════════════════════════════════════════════

class TestNonDominatedMask:
    """U-31: Non-dominated filtering correctness."""

    def test_simple_3d(self):
        F = np.array([
            [1.0, 3.0, 2.0],  # non-dominated
            [2.0, 1.0, 3.0],  # non-dominated
            [3.0, 2.0, 1.0],  # non-dominated
            [4.0, 4.0, 4.0],  # dominated by all above
        ])
        mask = non_dominated_mask(F)
        assert np.array_equal(mask, [True, True, True, False])

    def test_all_non_dominated(self):
        F = np.array([[1.0, 3.0], [2.0, 2.0], [3.0, 1.0]])
        mask = non_dominated_mask(F)
        assert np.all(mask)

    def test_single_point(self):
        F = np.array([[1.0, 2.0, 3.0]])
        mask = non_dominated_mask(F)
        assert np.array_equal(mask, [True])

    def test_empty(self):
        F = np.empty((0, 3))
        mask = non_dominated_mask(F)
        assert len(mask) == 0

    def test_duplicates_without_unique(self):
        """Identical vectors do not dominate each other — both are kept."""
        F = np.array([
            [1.0, 2.0],
            [1.0, 2.0],
            [3.0, 3.0],
        ])
        mask = non_dominated_mask(F, unique=False)
        assert np.array_equal(mask, [True, True, False])

    def test_duplicates_with_unique(self):
        """PM-16: unique=True keeps only the first of duplicate vectors."""
        F = np.array([
            [1.0, 2.0],
            [1.0, 2.0],
            [3.0, 3.0],
        ])
        mask = non_dominated_mask(F, unique=True)
        assert np.array_equal(mask, [True, False, False])

    def test_raises_on_1d(self):
        with pytest.raises(ValueError, match="2-D"):
            non_dominated_mask(np.array([1.0, 2.0, 3.0]))

    def test_raises_on_nan(self):
        with pytest.raises(ValueError, match="NaN"):
            non_dominated_mask(np.array([[1.0, np.nan], [2.0, 3.0]]))

    def test_raises_on_inf(self):
        with pytest.raises(ValueError, match="NaN or inf"):
            non_dominated_mask(np.array([[1.0, np.inf], [2.0, 3.0]]))

    def test_pm15_vs_bruteforce_random(self):
        """PM-15: non_dominated_mask vs O(N²) definition on 200 random sets."""
        rng = np.random.default_rng(42)
        for trial in range(200):
            N = rng.integers(2, 50)
            d = rng.integers(2, 5)
            F = rng.uniform(0, 10, size=(N, d))

            # Possibly insert some duplicates
            if trial % 5 == 0 and N > 3:
                F[N // 2] = F[0]  # exact duplicate
            if trial % 7 == 0 and N > 5:
                F[N // 3] = F[1] + 1e-15  # near-duplicate

            mask_fast = non_dominated_mask(F, unique=False)

            # Brute-force O(N²) reference
            mask_ref = np.ones(N, dtype=bool)
            for i in range(N):
                for j in range(N):
                    if i != j and dominates(F[j], F[i]):
                        mask_ref[i] = False
                        break

            np.testing.assert_array_equal(
                mask_fast, mask_ref,
                err_msg=f"Mismatch on trial {trial} with N={N}, d={d}"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# U-32: non_dominated_set() and union()
# ═══════════════════════════════════════════════════════════════════════════════

class TestNonDominatedSetAndUnion:
    """U-32: Set extraction and union."""

    def test_non_dominated_set(self):
        F = np.array([
            [1.0, 3.0],
            [4.0, 4.0],
            [3.0, 1.0],
        ])
        result = non_dominated_set(F)
        assert result.shape == (2, 2)
        # Both [1,3] and [3,1] should be in the result
        assert 1.0 in result[:, 0]
        assert 3.0 in result[:, 0]

    def test_union_two_fronts(self):
        A = np.array([[1.0, 3.0], [2.0, 2.0]])
        B = np.array([[0.5, 4.0], [3.0, 0.5]])
        result = union(A, B)
        # All 4 points are non-dominated
        assert result.shape[0] == 4

    def test_union_with_overlap(self):
        A = np.array([[1.0, 3.0], [2.0, 2.0]])
        B = np.array([[1.0, 3.0], [3.0, 1.0]])  # first point duplicates A
        result = union(A, B, unique=True)
        # [1,3] should appear once, plus [2,2] and [3,1]
        assert result.shape[0] == 3

    def test_union_one_dominates_other(self):
        A = np.array([[1.0, 1.0]])
        B = np.array([[2.0, 2.0]])
        result = union(A, B)
        assert result.shape == (1, 2)
        np.testing.assert_array_equal(result[0], [1.0, 1.0])

    def test_union_empty_fronts(self):
        A = np.array([[1.0, 2.0]])
        B = np.empty((0, 2))
        result = union(A, B)
        assert result.shape == (1, 2)


# ═══════════════════════════════════════════════════════════════════════════════
# U-33: dedupe()
# ═══════════════════════════════════════════════════════════════════════════════

class TestDedupe:
    """U-33: Deduplication."""

    def test_no_duplicates(self):
        F = np.array([[1.0, 2.0], [3.0, 4.0]])
        result = dedupe(F)
        np.testing.assert_array_equal(result, F)

    def test_exact_duplicates(self):
        F = np.array([[1.0, 2.0], [1.0, 2.0], [3.0, 4.0]])
        result = dedupe(F)
        assert result.shape == (2, 2)
        np.testing.assert_array_equal(result[0], [1.0, 2.0])
        np.testing.assert_array_equal(result[1], [3.0, 4.0])

    def test_near_duplicates(self):
        F = np.array([
            [1.0, 2.0],
            [1.0 + 1e-11, 2.0 - 1e-11],
            [3.0, 4.0],
        ])
        result = dedupe(F, rtol=1e-9, atol=1e-12)
        assert result.shape == (2, 2)

    def test_preserves_order(self):
        F = np.array([[3.0, 4.0], [1.0, 2.0], [3.0, 4.0]])
        result = dedupe(F)
        np.testing.assert_array_equal(result[0], [3.0, 4.0])
        np.testing.assert_array_equal(result[1], [1.0, 2.0])

    def test_empty(self):
        F = np.empty((0, 3))
        result = dedupe(F)
        assert result.shape == (0, 3)


# ═══════════════════════════════════════════════════════════════════════════════
# Performance: non_dominated_mask on 5000 points
# ═══════════════════════════════════════════════════════════════════════════════

class TestPerformance:
    """AC-P3-2: Performance of non_dominated_mask."""

    @pytest.mark.slow
    def test_performance_5000_points(self):
        """non_dominated_mask on 5000 random 3-D points should be < 2s."""
        import time
        rng = np.random.default_rng(0)
        F = rng.uniform(0, 1, size=(5000, 3))
        t0 = time.perf_counter()
        mask = non_dominated_mask(F)
        elapsed = time.perf_counter() - t0
        print(f"\nnon_dominated_mask(5000, 3): {elapsed:.3f}s, "
              f"front size = {mask.sum()}")
        # Provisional threshold: < 2s
        assert elapsed < 2.0, f"Took {elapsed:.3f}s, expected < 2s"

