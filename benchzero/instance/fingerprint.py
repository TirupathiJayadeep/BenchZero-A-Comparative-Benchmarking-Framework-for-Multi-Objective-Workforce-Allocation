"""Instance fingerprinting for reproducibility verification.

Computes a SHA-256 hash of all numerical arrays of a WAPInstance in canonical
byte order.  Two instances with the same fingerprint have identical data.
The fingerprint is independent of Python version, platform byte order and
array strides (we always hash the C-contiguous little-endian representation).
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from benchzero.instance.instance import WAPInstance


def instance_fingerprint(inst: "WAPInstance") -> str:
    """Compute a SHA-256 fingerprint of all instance arrays.

    Parameters
    ----------
    inst : WAPInstance
        The instance to fingerprint.

    Returns
    -------
    str
        Hex-encoded SHA-256 digest.

    Notes
    -----
    The hash covers, in order: id (UTF-8), n, m, K, seed (as little-endian
    int64), then the arrays cost, capacity, skills, availability (as uint8),
    demand, duration, staffing (as int64) — each as C-contiguous little-endian
    bytes.  This matches the ``BENCHMARK_DESIGN.md`` §4 fingerprint spec.
    """
    h = hashlib.sha256()

    # Scalar identifiers
    h.update(inst.id.encode("utf-8"))
    h.update(np.int64(inst.n).tobytes())
    h.update(np.int64(inst.m).tobytes())
    h.update(np.int64(inst.K).tobytes())
    h.update(np.int64(inst.seed).tobytes())

    # Numerical arrays — always C-contiguous little-endian
    for arr in [inst.cost, inst.capacity, inst.skills]:
        h.update(np.ascontiguousarray(arr, dtype="<f8").tobytes())

    # Availability as uint8
    h.update(np.ascontiguousarray(inst.availability.astype(np.uint8), dtype="<u1").tobytes())

    for arr in [inst.demand, inst.duration]:
        h.update(np.ascontiguousarray(arr, dtype="<f8").tobytes())

    # Staffing as int64
    h.update(np.ascontiguousarray(inst.staffing, dtype="<i8").tobytes())

    return h.hexdigest()

