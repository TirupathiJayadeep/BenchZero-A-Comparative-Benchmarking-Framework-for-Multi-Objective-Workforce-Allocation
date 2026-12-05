"""Empirical reference front construction.

See PARETO_METRICS.md §3 and Algorithm 1 steps 3–4.
Constructs the non-dominated, deduplicated 4D reference front R(I) from all
evaluated solutions on instance I (f4 = 0 for feasible, f4 > 0 when penalized).
"""

from __future__ import annotations

import numpy as np

from benchzero.errors import MetricsError
from benchzero.pareto.dominance import non_dominated_mask


def build_reference_front(
    list_of_F4: list[np.ndarray],
    solver_names: list[str] | None = None,
    instance_id: str = "unknown",
) -> tuple[np.ndarray, dict[str, int]]:
    """Build the empirical 4D reference front R from all runs on an instance.

    Parameters
    ----------
    list_of_F4 : list[np.ndarray]
        List of arrays, each of shape (N_i, 4), containing (f1, f2, f3, f4)
        vectors from each valid run on the instance.
    solver_names : list[str] | None, optional
        Parallel list of solver names for each array in list_of_F4 to track
        first-contributor counts.
    instance_id : str, optional
        Instance identifier for error messages.

    Returns
    -------
    R : np.ndarray, shape (P, 4)
        Non-dominated, deduplicated reference front sorted lexicographically.
    contributions : dict[str, int]
        Mapping from solver name to number of reference points first contributed.

    Raises
    ------
    MetricsError
        If the resulting reference front is empty (no solutions found by any solver).
    """
    valid_blocks: list[np.ndarray] = []
    block_solvers: list[str] = []

    for idx, f_block in enumerate(list_of_F4):
        if f_block is None or len(f_block) == 0:
            continue
        arr = np.asarray(f_block, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] != 4:
            raise ValueError(f"Each F4 block must have shape (N, 4), got {arr.shape}")
        valid_blocks.append(arr)
        s_name = solver_names[idx] if solver_names and idx < len(solver_names) else f"run_{idx}"
        block_solvers.extend([s_name] * len(arr))

    if not valid_blocks:
        raise MetricsError(f"Empty reference front for instance '{instance_id}': no solutions")

    all_F4 = np.vstack(valid_blocks)
    all_solvers = np.array(block_solvers)

    # Compute non-dominated mask with unique=True
    mask = non_dominated_mask(all_F4, unique=True)
    R = all_F4[mask]
    R_solvers = all_solvers[mask]

    if len(R) == 0:
        raise MetricsError(f"Empty reference front for instance '{instance_id}': no non-dominated solutions")

    # Contributions dictionary
    unique_solvers = set(block_solvers)
    contributions = {s: 0 for s in unique_solvers}
    for s in R_solvers:
        contributions[s] = contributions.get(s, 0) + 1

    return R, contributions

