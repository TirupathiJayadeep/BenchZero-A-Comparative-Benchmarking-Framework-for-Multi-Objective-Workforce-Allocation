"""Non-dominated feasible archive.

Maintains a set of non-dominated objective vectors with associated payloads
(e.g., bit-packed decision matrices).  Used by metaheuristic solvers to
collect the final output front.

This module is dimension-agnostic and does not depend on any pending decision.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from benchzero.pareto.dominance import non_dominated_mask, dedupe


class Archive:
    """Non-dominated feasible archive with payload tracking.

    Parameters
    ----------
    dim : int
        Number of objective dimensions (e.g. 3 for f1, f2, f3).
    cap : int or None
        Maximum archive capacity.  If None (default), no limit is applied.
        When a limit is set and the archive exceeds it after an update,
        crowding-distance pruning is used (not yet implemented; raises
        NotImplementedError if the cap is hit).

    Attributes
    ----------
    F : np.ndarray, shape (M, dim)
        Current non-dominated objective vectors.
    payload : list
        Corresponding payloads, one per row of F.
    """

    def __init__(self, dim: int, cap: int | None = None):
        self.dim = dim
        self.cap = cap
        self._F: np.ndarray = np.empty((0, dim), dtype=np.float64)
        self._payload: list[Any] = []

    @property
    def F(self) -> np.ndarray:
        """Current non-dominated objective vectors, shape (M, dim)."""
        return self._F

    @property
    def payload(self) -> list:
        """Payloads corresponding to each row of F."""
        return list(self._payload)

    @property
    def size(self) -> int:
        """Number of solutions in the archive."""
        return len(self._F)

    def update(self, F_new: np.ndarray, payload_new: list[Any]) -> int:
        """Add new solutions and filter to maintain non-domination.

        Parameters
        ----------
        F_new : np.ndarray, shape (k, dim)
            New objective vectors.
        payload_new : list
            Corresponding payloads, length k.

        Returns
        -------
        int
            Number of solutions in the archive after the update.

        Raises
        ------
        ValueError
            If F_new and payload_new have mismatched lengths.
        """
        if len(F_new) == 0:
            return self.size

        if len(F_new) != len(payload_new):
            raise ValueError(
                f"Mismatched lengths: F_new has {len(F_new)} rows but payload_new has "
                f"{len(payload_new)} entries"
            )

        if F_new.ndim != 2 or F_new.shape[1] != self.dim:
            raise ValueError(
                f"F_new must have shape (k, {self.dim}), got {F_new.shape}"
            )

        # Merge old and new
        if self.size > 0:
            merged_F = np.vstack([self._F, F_new])
            merged_payload = list(self._payload) + list(payload_new)
        else:
            merged_F = np.asarray(F_new, dtype=np.float64)
            merged_payload = list(payload_new)

        # Filter: non-dominated and unique
        mask = non_dominated_mask(merged_F, unique=True)
        self._F = merged_F[mask].copy()
        self._payload = [p for p, m in zip(merged_payload, mask) if m]

        # Capacity check
        if self.cap is not None and self.size > self.cap:
            raise NotImplementedError(
                f"Archive capacity {self.cap} exceeded ({self.size} members); "
                f"crowding-distance pruning is not yet implemented"
            )

        return self.size

    def clear(self) -> None:
        """Remove all solutions from the archive."""
        self._F = np.empty((0, self.dim), dtype=np.float64)
        self._payload = []

