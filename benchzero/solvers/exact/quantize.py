"""Safe quantization for integer CP-SAT model.

Implements quantization rules specified in MATHEMATICAL_MODEL.md §8.2.
All rounding rules are provably safe: quantized-feasible => original-feasible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from benchzero.instance.instance import WAPInstance


@dataclass(frozen=True)
class QuantizedInstance:
    """Immutable integer-quantized instance representation.

    Attributes
    ----------
    n : int
        Number of workers.
    m : int
        Number of tasks.
    K : int
        Number of skill categories.
    h_prime : np.ndarray
        Integer task durations in centi-hours: ceil(100 * h_j - 1e-9).
    c_prime : np.ndarray
        Integer worker capacities in centi-hours: floor(100 * c_i + 1e-9).
    rho_prime : np.ndarray
        Integer worker hourly cost rates in cents/hour: round(100 * rho_i).
    s_prime : np.ndarray
        Integer worker skill levels: round(1000 * s_ik).
    d_prime : np.ndarray
        Integer task skill demands: round(1000 * d_jk).
    r : np.ndarray
        Staffing requirements (int, unchanged).
    availability : np.ndarray
        Worker availability matrix (bool/int, unchanged).
    max_abs_rounding_error : dict[str, float]
        Maximum absolute rounding error per quantity in original physical units.
    """

    n: int
    m: int
    K: int
    h_prime: np.ndarray
    c_prime: np.ndarray
    rho_prime: np.ndarray
    s_prime: np.ndarray
    d_prime: np.ndarray
    r: np.ndarray
    availability: np.ndarray
    max_abs_rounding_error: dict[str, float]

    @property
    def m_prime(self) -> np.ndarray:
        """Per-assignment integer skill shortfall matrix M'_ij = sum_k max(0, d'_jk - s'_ik)."""
        diff = np.maximum(0, self.d_prime[None, :, :] - self.s_prime[:, None, :])
        return np.sum(diff, axis=2, dtype=np.int64)


def quantize_instance(instance: WAPInstance) -> QuantizedInstance:
    """Quantize a WAPInstance to integer values using safe rounding rules.

    Rules (MATHEMATICAL_MODEL.md §8.2):
    - duration h_j: h'_j = ceil(100 * h_j - 1e-9)   (round UP, centi-hours)
    - capacity c_i: c'_i = floor(100 * c_i + 1e-9)  (round DOWN, centi-hours)
    - cost rho_i:   rho'_i = round(100 * rho_i)     (nearest, cents/hour)
    - skill s_ik:   s'_ik = round(1000 * s_ik)      (nearest)
    - demand d_jk:  d'_jk = round(1000 * d_jk)      (nearest)
    - staffing r_j: unchanged
    - availability: unchanged

    Parameters
    ----------
    instance : WAPInstance
        Continuous input problem instance.

    Returns
    -------
    QuantizedInstance
        Quantized integer data with tracked rounding error metadata.
    """
    # 1. Durations (centi-hours, round UP)
    h_prime = np.ceil(100.0 * instance.duration - 1e-9).astype(np.int64)
    err_h = float(np.max(np.abs(h_prime / 100.0 - instance.duration)))

    # 2. Capacities (centi-hours, round DOWN)
    c_prime = np.floor(100.0 * instance.capacity + 1e-9).astype(np.int64)
    err_c = float(np.max(np.abs(c_prime / 100.0 - instance.capacity)))

    # 3. Costs (cents/hour, nearest)
    rho_prime = np.round(100.0 * instance.cost).astype(np.int64)
    err_rho = float(np.max(np.abs(rho_prime / 100.0 - instance.cost)))

    # 4. Skills (nearest, factor 1000)
    s_prime = np.round(1000.0 * instance.skills).astype(np.int64)
    err_s = float(np.max(np.abs(s_prime / 1000.0 - instance.skills)))

    # 5. Demands (nearest, factor 1000)
    d_prime = np.round(1000.0 * instance.demand).astype(np.int64)
    err_d = float(np.max(np.abs(d_prime / 1000.0 - instance.demand)))

    max_abs_err: dict[str, float] = {
        "duration": err_h,
        "capacity": err_c,
        "cost": err_rho,
        "skills": err_s,
        "demands": err_d,
    }

    return QuantizedInstance(
        n=instance.n,
        m=instance.m,
        K=instance.K,
        h_prime=h_prime,
        c_prime=c_prime,
        rho_prime=rho_prime,
        s_prime=s_prime,
        d_prime=d_prime,
        r=instance.staffing.copy(),
        availability=instance.availability.copy(),
        max_abs_rounding_error=max_abs_err,
    )


def compute_quantized_objectives(
    q: QuantizedInstance, X: np.ndarray
) -> tuple[int, int, int]:
    """Compute exact integer objectives (F1', V', F3') on quantized instance.

    Parameters
    ----------
    q : QuantizedInstance
    X : np.ndarray
        Binary assignment matrix (n, m).

    Returns
    -------
    tuple[int, int, int]
        (F1_prime, V_prime, F3_prime)
    """
    n = q.n
    # F1': total cost in cents
    loads = X @ q.h_prime  # (n,)
    f1_prime = int(np.sum(q.rho_prime * loads))

    # V': n * sum(L_i^2) - (sum L_i)^2
    sum_sq = int(np.sum(loads.astype(object) ** 2))
    sum_loads = int(np.sum(loads))
    v_prime = int(n * sum_sq - sum_loads**2)

    # F3': per-assignment skill mismatch (Eq. 4): sum_{i,j} x_{ij} sum_k max(0, d'_jk - s'_ik)
    f3_prime = int(np.sum(q.m_prime * X))

    return f1_prime, v_prime, f3_prime


def is_quantized_feasible(q: QuantizedInstance, X: np.ndarray) -> bool:
    """Check whether binary assignment X satisfies all quantized constraints.

    Constraints:
    - C1': loads <= c'_i
    - C2: availability: X_ij <= A_ij
    - C3: staffing: sum_i X_ij >= r_j
    - C4: binary: X_ij in {0, 1}
    """
    # C4
    if not np.all(np.isin(X, [0, 1])):
        return False
    # C2
    if np.any(X > q.availability):
        return False
    # C3
    if np.any(np.sum(X, axis=0) < q.r):
        return False
    # C1'
    loads = X @ q.h_prime
    if np.any(loads > q.c_prime):
        return False
    return True
