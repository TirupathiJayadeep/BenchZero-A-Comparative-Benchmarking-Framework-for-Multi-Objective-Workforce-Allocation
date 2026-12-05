"""Pareto front normalization into [0, 1]^4.

See PARETO_METRICS.md §2 and DECISION_REGISTER.md D7 / Phase 2 F1.
Normalizes objectives using ideal and nadir points from the empirical reference front R:
  ideal_k = min_{z in R} z_k
  nadir_k = max_{z in R} z_k
  range_k = nadir_k - ideal_k
If range_k < 1e-12, set range_k = 1.0 (degenerate coordinate maps to 0.0).
Normalized vector: f_tilde_k = (f_k - ideal_k) / range_k.
"""

from __future__ import annotations

import dataclasses
import numpy as np


@dataclasses.dataclass(frozen=True)
class Normalizer:
    """Normalizer for mapping 4D objective vectors to [0, 1]^4 based on reference front R."""

    ideal: np.ndarray
    nadir: np.ndarray
    range: np.ndarray

    @classmethod
    def from_reference(cls, R: np.ndarray) -> Normalizer:
        """Construct normalizer from a reference front R of shape (P, 4)."""
        R = np.asarray(R, dtype=np.float64)
        if R.ndim != 2 or R.shape[1] != 4:
            raise ValueError(f"Reference front R must have shape (P, 4), got {R.shape}")
        if len(R) == 0:
            raise ValueError("Cannot construct Normalizer from an empty reference front")

        ideal = np.min(R, axis=0)
        nadir = np.max(R, axis=0)
        rng = nadir - ideal

        # If range_k < 1e-12 set range_k = 1.0 (degenerate coordinate maps to 0.0)
        rng = np.where(rng < 1e-12, 1.0, rng)

        return cls(ideal=ideal, nadir=nadir, range=rng)

    def apply(self, F: np.ndarray) -> np.ndarray:
        """Apply normalization mapping to an array of points F (N, 4).

        Parameters
        ----------
        F : np.ndarray, shape (N, 4)

        Returns
        -------
        np.ndarray, shape (N, 4)
        """
        F = np.asarray(F, dtype=np.float64)
        if len(F) == 0:
            return np.empty((0, 4), dtype=np.float64)
        if F.ndim != 2 or F.shape[1] != 4:
            raise ValueError(f"Points F must have shape (N, 4), got {F.shape}")

        return (F - self.ideal) / self.range

