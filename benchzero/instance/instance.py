"""
WAPInstance — the core data model for a Workforce Allocation Problem instance.

All arrays use NumPy.  An instance is fully determined by its config dict + seed,
so it can always be regenerated from JSON without pickles.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import numpy as np


@dataclasses.dataclass(frozen=True)
class WAPInstance:
    """An immutable workforce-allocation problem instance.

    Attributes
    ----------
    id : str
        Human-readable identifier (e.g. "S1", "M3").
    n : int
        Number of workers.
    m : int
        Number of tasks.
    K : int
        Number of skill dimensions.
    cost : np.ndarray, shape (n,)
        Hourly cost ρ_i for each worker.
    capacity : np.ndarray, shape (n,)
        Maximum total work-hours c_i for each worker.
    skills : np.ndarray, shape (n, K)
        Skill proficiency s_ik of worker i in skill k.
    availability : np.ndarray, shape (n, m), dtype bool
        A_ij = True if worker i is available for task j.
    demand : np.ndarray, shape (m, K)
        Skill demand d_jk of task j in skill k.
    duration : np.ndarray, shape (m,)
        Duration h_j of each task.
    staffing : np.ndarray, shape (m,), dtype int
        Minimum number of workers r_j required for each task.
    seed : int
        Generator seed used to create this instance.
    config : dict
        The full config dict that was used (for provenance).
    """

    id: str
    n: int
    m: int
    K: int
    cost: np.ndarray           # (n,)
    capacity: np.ndarray       # (n,)
    skills: np.ndarray         # (n, K)
    availability: np.ndarray   # (n, m) bool
    demand: np.ndarray         # (m, K)
    duration: np.ndarray       # (m,)
    staffing: np.ndarray       # (m,) int
    seed: int = 0
    config: dict = dataclasses.field(default_factory=dict)

    # Allow numpy arrays in frozen dataclass
    class __dataclass_params__:
        eq = False

    def __post_init__(self):
        """Validate shapes."""
        assert self.cost.shape == (self.n,), f"cost shape {self.cost.shape} != ({self.n},)"
        assert self.capacity.shape == (self.n,), f"capacity shape {self.capacity.shape}"
        assert self.skills.shape == (self.n, self.K), f"skills shape {self.skills.shape}"
        assert self.availability.shape == (self.n, self.m), f"availability shape {self.availability.shape}"
        assert self.demand.shape == (self.m, self.K), f"demand shape {self.demand.shape}"
        assert self.duration.shape == (self.m,), f"duration shape {self.duration.shape}"
        assert self.staffing.shape == (self.m,), f"staffing shape {self.staffing.shape}"

    def summary(self) -> str:
        """One-line human-readable summary."""
        avail_density = self.availability.mean()
        return (
            f"Instance {self.id}: n={self.n}, m={self.m}, K={self.K}, "
            f"avail_density={avail_density:.2f}, seed={self.seed}"
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-safe dict (for provenance logging)."""
        return {
            "id": self.id,
            "n": self.n,
            "m": self.m,
            "K": self.K,
            "seed": self.seed,
            "config": self.config,
            "cost_checksum": int(np.sum(self.cost * 1000)),
            "avail_density": float(self.availability.mean()),
        }
