"""Tests for benchzero.pareto.archive — non-dominated feasible archive."""

import numpy as np
import pytest

from benchzero.pareto.archive import Archive


class TestArchive:
    """Tests for the Archive class."""

    def test_empty_archive(self):
        archive = Archive(dim=3)
        assert archive.size == 0
        assert archive.F.shape == (0, 3)
        assert archive.payload == []

    def test_single_update(self):
        archive = Archive(dim=3)
        # Mutually non-dominated points
        F = np.array([[1.0, 5.0, 3.0], [4.0, 2.0, 3.0]])
        archive.update(F, ["a", "b"])
        assert archive.size == 2

    def test_dominated_removed(self):
        archive = Archive(dim=2)
        archive.update(
            np.array([[1.0, 2.0], [3.0, 4.0]]),
            ["good", "bad"],
        )
        # [3,4] is dominated by [1,2]
        assert archive.size == 1
        np.testing.assert_array_equal(archive.F[0], [1.0, 2.0])
        assert archive.payload == ["good"]

    def test_new_dominates_old(self):
        archive = Archive(dim=2)
        archive.update(np.array([[3.0, 3.0]]), ["old"])
        assert archive.size == 1
        archive.update(np.array([[1.0, 1.0]]), ["new"])
        # New point dominates old
        assert archive.size == 1
        np.testing.assert_array_equal(archive.F[0], [1.0, 1.0])
        assert archive.payload == ["new"]

    def test_non_dominated_accumulation(self):
        archive = Archive(dim=2)
        archive.update(np.array([[1.0, 3.0]]), ["a"])
        archive.update(np.array([[3.0, 1.0]]), ["b"])
        # Both non-dominated
        assert archive.size == 2

    def test_empty_update_no_change(self):
        archive = Archive(dim=3)
        archive.update(np.array([[1.0, 2.0, 3.0]]), ["a"])
        archive.update(np.empty((0, 3)), [])
        assert archive.size == 1

    def test_duplicates_removed(self):
        archive = Archive(dim=2)
        archive.update(
            np.array([[1.0, 2.0], [1.0, 2.0]]),
            ["first", "second"],
        )
        # unique=True keeps only the first
        assert archive.size == 1
        assert archive.payload == ["first"]

    def test_clear(self):
        archive = Archive(dim=2)
        archive.update(np.array([[1.0, 2.0]]), ["a"])
        archive.clear()
        assert archive.size == 0
        assert archive.F.shape == (0, 2)

    def test_mismatched_lengths_raises(self):
        archive = Archive(dim=2)
        with pytest.raises(ValueError, match="[Mm]ismatched"):
            archive.update(np.array([[1.0, 2.0]]), ["a", "b"])

    def test_wrong_dim_raises(self):
        archive = Archive(dim=3)
        with pytest.raises(ValueError, match="shape"):
            archive.update(np.array([[1.0, 2.0]]), ["a"])

    def test_multiple_updates_maintain_invariant(self):
        """After many updates, all archive members are mutually non-dominated."""
        rng = np.random.default_rng(99)
        archive = Archive(dim=3)
        for _ in range(50):
            F = rng.uniform(0, 10, size=(5, 3))
            payload = list(range(5))
            archive.update(F, payload)

        # Verify mutual non-domination
        F = archive.F
        for i in range(len(F)):
            for j in range(len(F)):
                if i != j:
                    assert not (np.all(F[j] <= F[i]) and np.any(F[j] < F[i])), (
                        f"Point {j} dominates point {i} in archive"
                    )

    def test_3d_archive_scenario(self):
        """Realistic 3-D scenario matching solver output."""
        archive = Archive(dim=3)

        # Batch 1: initial population feasible members
        F1 = np.array([
            [100.0, 5.0, 2.0],
            [200.0, 2.0, 1.0],
            [150.0, 3.0, 3.0],  # dominated by one of the above
        ])
        archive.update(F1, ["x1", "x2", "x3"])

        # Batch 2: generation 1 feasible child
        F2 = np.array([[120.0, 4.0, 1.5]])
        archive.update(F2, ["x4"])

        # All non-dominated members should remain
        assert archive.size >= 2
        # Verify no domination
        F = archive.F
        for i in range(len(F)):
            for j in range(len(F)):
                if i != j:
                    assert not (np.all(F[j] <= F[i]) and np.any(F[j] < F[i]))

