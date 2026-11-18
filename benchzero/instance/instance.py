"""WAPInstance — the core data model for a Workforce Allocation Problem instance.

All arrays use NumPy and are made read-only after initialization.
Instances are immutable and deterministic.
See SYSTEM_ARCHITECTURE.md §4.1 and MATHEMATICAL_MODEL.md §1–2.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np

from benchzero.errors import InstanceValidationError


@dataclasses.dataclass(frozen=True, eq=False)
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
        Hourly cost rho_i for each worker (rho_i > 0).
    capacity : np.ndarray, shape (n,)
        Maximum total work-hours c_i for each worker (c_i > 0).
    skills : np.ndarray, shape (n, K)
        Skill capacity s_ik of worker i in skill k (s_ik >= 0).
    availability : np.ndarray, shape (n, m), dtype bool
        A_ij = True if worker i is available for task j.
    demand : np.ndarray, shape (m, K)
        Skill demand d_jk of task j in skill k (d_jk >= 0).
    duration : np.ndarray, shape (m,)
        Duration h_j of each task (h_j > 0).
    staffing : np.ndarray, shape (m,), dtype int
        Minimum number of workers r_j required for each task (r_j >= 1).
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

    def validate(self) -> None:
        """Validate shapes, positivity, and necessary feasibility conditions.

        Raises
        ------
        InstanceValidationError
            If any check fails, naming the offending field or task.
        """
        # 1. Shapes
        if self.cost.shape != (self.n,):
            raise InstanceValidationError(f"Instance {self.id}: cost shape {self.cost.shape} != ({self.n},)")
        if self.capacity.shape != (self.n,):
            raise InstanceValidationError(f"Instance {self.id}: capacity shape {self.capacity.shape} != ({self.n},)")
        if self.skills.shape != (self.n, self.K):
            raise InstanceValidationError(f"Instance {self.id}: skills shape {self.skills.shape} != ({self.n}, {self.K})")
        if self.availability.shape != (self.n, self.m):
            raise InstanceValidationError(f"Instance {self.id}: availability shape {self.availability.shape} != ({self.n}, {self.m})")
        if self.demand.shape != (self.m, self.K):
            raise InstanceValidationError(f"Instance {self.id}: demand shape {self.demand.shape} != ({self.m}, {self.K})")
        if self.duration.shape != (self.m,):
            raise InstanceValidationError(f"Instance {self.id}: duration shape {self.duration.shape} != ({self.m},)")
        if self.staffing.shape != (self.m,):
            raise InstanceValidationError(f"Instance {self.id}: staffing shape {self.staffing.shape} != ({self.m},)")

        # 2. Finite checks
        for name, arr in [
            ("cost", self.cost),
            ("capacity", self.capacity),
            ("skills", self.skills),
            ("demand", self.demand),
            ("duration", self.duration),
            ("staffing", self.staffing),
        ]:
            if not np.all(np.isfinite(arr)):
                raise InstanceValidationError(f"Instance {self.id}: {name} contains non-finite values (NaN or inf)")

        # 3. Value positivity / non-negativity
        if np.any(self.cost <= 0):
            raise InstanceValidationError(f"Instance {self.id}: cost must be strictly positive (> 0)")
        if np.any(self.capacity <= 0):
            raise InstanceValidationError(f"Instance {self.id}: capacity must be strictly positive (> 0)")
        if np.any(self.duration <= 0):
            raise InstanceValidationError(f"Instance {self.id}: duration must be strictly positive (> 0)")
        if np.any(self.staffing < 1):
            raise InstanceValidationError(f"Instance {self.id}: staffing must be at least 1")
        if np.any(self.skills < 0):
            raise InstanceValidationError(f"Instance {self.id}: skills must be non-negative (>= 0)")
        if np.any(self.demand < 0):
            raise InstanceValidationError(f"Instance {self.id}: demand must be non-negative (>= 0)")

        # 4. Necessary feasibility: staffing <= available workers for every task
        avail_per_task = np.sum(self.availability, axis=0)  # (m,)
        under_available = np.where(self.staffing > avail_per_task)[0]
        if len(under_available) > 0:
            j = under_available[0]
            raise InstanceValidationError(
                f"Instance {self.id}: task {j} staffing requirement ({self.staffing[j]}) "
                f"exceeds available workers ({avail_per_task[j]})"
            )

    def __post_init__(self):
        """Validate and set arrays read-only."""
        self.validate()

        # Set read-only flags on all numpy arrays to guarantee immutability
        for arr in [
            self.cost,
            self.capacity,
            self.skills,
            self.availability,
            self.demand,
            self.duration,
            self.staffing,
        ]:
            arr.setflags(write=False)

    @property
    def regime(self) -> str:
        """Instance size regime per paper classification.

        Returns
        -------
        str
            "small" if n <= 50, "medium" if 50 < n <= 200, else "large".
        """
        if self.n <= 50:
            return "small"
        elif self.n <= 200:
            return "medium"
        return "large"

    def summary(self) -> str:
        """One-line human-readable summary."""
        avail_density = float(self.availability.mean())
        return (
            f"Instance {self.id} ({self.regime}): n={self.n}, m={self.m}, K={self.K}, "
            f"avail_density={avail_density:.2f}, seed={self.seed}"
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata and fingerprint to a JSON-safe dict."""
        from benchzero.instance.fingerprint import instance_fingerprint

        return {
            "id": self.id,
            "regime": self.regime,
            "n": self.n,
            "m": self.m,
            "K": self.K,
            "seed": self.seed,
            "fingerprint": instance_fingerprint(self),
            "avail_density": float(self.availability.mean()),
            "config": self.config,
        }
