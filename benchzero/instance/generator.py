"""
Parameterized WAP instance generator.

Generates workforce-allocation problem instances from a configuration dict.
Each instance is fully reproducible from its config + seed.  The generator
resamples until a feasible assignment exists (checked via a greedy probe).
"""

from __future__ import annotations

import json
import pathlib
from typing import Optional

import numpy as np

from benchzero.instance.instance import WAPInstance


def generate_instance(cfg: dict) -> WAPInstance:
    """Generate a single WAPInstance from a config dict.

    Parameters
    ----------
    cfg : dict
        Must contain: id, n, m, K, sigma_skill, sigma_demand, rho_avail, seed.

    Returns
    -------
    WAPInstance
        A validated, feasible instance.

    Raises
    ------
    RuntimeError
        If no feasible assignment is found after 100 resampling attempts.
    """
    inst_id = cfg["id"]
    n = cfg["n"]
    m = cfg["m"]
    K = cfg["K"]
    sigma_skill = cfg["sigma_skill"]
    sigma_demand = cfg["sigma_demand"]
    rho_avail = cfg["rho_avail"]
    seed = cfg["seed"]

    rng = np.random.default_rng(seed)

    for attempt in range(100):
        # ── Worker attributes ────────────────────────────────────────────
        # Hourly cost: uniform in [10, 50]
        cost = rng.uniform(10.0, 50.0, size=n)

        # Skills: log-normal, clipped to [0, 1]
        raw_skills = rng.lognormal(mean=0.0, sigma=sigma_skill, size=(n, K))
        skills = np.clip(raw_skills / raw_skills.max(), 0.0, 1.0)

        # Task durations: uniform in [2, 10] hours
        duration = rng.uniform(2.0, 10.0, size=m)

        # Worker capacity: enough to handle 2–4 average-duration tasks
        avg_dur = duration.mean()
        capacity = rng.uniform(2.0 * avg_dur, 4.0 * avg_dur, size=n)

        # Availability: Bernoulli with density rho_avail
        availability = rng.random(size=(n, m)) < rho_avail

        # ── Task attributes ──────────────────────────────────────────────
        # Skill demand: log-normal, scaled to [0, 1]
        raw_demand = rng.lognormal(mean=0.0, sigma=sigma_demand, size=(m, K))
        demand = np.clip(raw_demand / raw_demand.max(), 0.0, 1.0)

        # Staffing requirement: 1 to max(2, n//m)
        max_staff = max(2, n // m)
        staffing = rng.integers(1, max_staff + 1, size=m)

        # ── Feasibility check ────────────────────────────────────────────
        if _greedy_feasibility_check(n, m, capacity, availability, duration, staffing):
            return WAPInstance(
                id=inst_id,
                n=n,
                m=m,
                K=K,
                cost=cost,
                capacity=capacity,
                skills=skills,
                availability=availability,
                demand=demand,
                duration=duration,
                staffing=staffing.astype(int),
                seed=seed,
                config=cfg,
            )

        # Bump seed deterministically for next attempt
        rng = np.random.default_rng(seed + 1000 * (attempt + 1))

    raise RuntimeError(
        f"Instance {inst_id}: no feasible assignment found after 100 attempts "
        f"(n={n}, m={m}, rho_avail={rho_avail})"
    )


def _greedy_feasibility_check(
    n: int,
    m: int,
    capacity: np.ndarray,
    availability: np.ndarray,
    duration: np.ndarray,
    staffing: np.ndarray,
) -> bool:
    """Quick greedy check: can each task get enough available workers?

    Assigns workers to tasks (largest staffing first) greedily.  Returns True
    if all tasks can be staffed within capacity constraints.
    """
    remaining_cap = capacity.copy()
    task_order = np.argsort(-staffing)  # largest requirement first

    for j in task_order:
        # Available workers with enough remaining capacity
        eligible = np.where(availability[:, j] & (remaining_cap >= duration[j]))[0]
        needed = staffing[j]

        if len(eligible) < needed:
            return False

        # Assign the first `needed` eligible workers (cheapest check is not needed here)
        assigned = eligible[:needed]
        remaining_cap[assigned] -= duration[j]

    return True


def generate_all_instances(config_path: Optional[str | pathlib.Path] = None) -> list[WAPInstance]:
    """Generate all 15 benchmark instances from the config file.

    Parameters
    ----------
    config_path : str or Path, optional
        Path to configs/instances.json.  Defaults to the project root.

    Returns
    -------
    list[WAPInstance]
        All generated instances, in config order.
    """
    if config_path is None:
        config_path = (
            pathlib.Path(__file__).resolve().parent.parent.parent
            / "configs"
            / "instances.json"
        )

    with open(config_path, "r") as f:
        config = json.load(f)

    instances = []
    for inst_cfg in config["instances"]:
        inst = generate_instance(inst_cfg)
        instances.append(inst)
        print(f"  [OK] {inst.summary()}")

    return instances


def has_nontrivial_front(instance: WAPInstance, n_random: int = 200, min_front_size: int = 3) -> bool:
    """Check that random assignments produce at least `min_front_size` non-dominated points.

    This ensures the instance isn't degenerate (e.g. all tasks trivially assigned).
    """
    from benchzero.instance.objectives import evaluate_batch
    from benchzero.instance.pareto import non_dominated_filter

    rng = np.random.default_rng(0)
    Xs = []
    for _ in range(n_random):
        X = (rng.random(size=(instance.n, instance.m)) > 0.5).astype(float)
        # Apply availability mask
        X *= instance.availability
        Xs.append(X)

    Xs = np.array(Xs)  # (n_random, n, m)
    F = evaluate_batch(instance, Xs)

    # Only keep feasible (f4 == 0)
    feasible = F[:, 3] == 0.0
    if feasible.sum() < min_front_size:
        # Relax: also include near-feasible (f4 < 1)
        feasible = F[:, 3] < 1.0

    if feasible.sum() < min_front_size:
        return False

    F_feas = F[feasible, :3]  # Indicator space (f1, f2, f3)
    mask = non_dominated_filter(F_feas)
    return mask.sum() >= min_front_size
