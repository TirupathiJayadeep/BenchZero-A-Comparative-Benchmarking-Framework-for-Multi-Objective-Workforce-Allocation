"""Job definitions and deterministic job generator for BenchZero benchmarks.

See BENCHMARK_DESIGN.md §5 and SYSTEM_ARCHITECTURE.md §4.2.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Sequence

import numpy as np

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import Family
from benchzero.solvers.registry import SOLVER_KEYS


@dataclass(frozen=True)
class Job:
    """A single benchmark job specification.

    Attributes
    ----------
    instance_id : str
        Target instance ID (e.g. 'S1', 'M2', 'L5').
    solver : str
        Solver key (e.g. 'greedy_cost', 'nsga2', 'cp_lex').
    family : Family
        Solver family.
    seed : int | None
        Seed for stochastic metaheuristics; None for deterministic solvers.
    is_not_run : bool
        True if the job is a pre-determined NOT_RUN record (e.g. exact on large).
    not_run_reason : str | None
        Reason string if is_not_run is True (e.g. 'exact_on_large=false').
    """

    instance_id: str
    solver: str
    family: Family
    seed: int | None = None
    is_not_run: bool = False
    not_run_reason: str | None = None

    @property
    def run_id(self) -> str:
        """Canonical run identifier."""
        s_part = f"s{self.seed}" if self.seed is not None else "sNA"
        return f"{self.instance_id}__{self.solver}__{s_part}"


def get_solver_family(solver_key: str) -> Family:
    """Return the Family enum for a solver key."""
    if solver_key in ("greedy_cost", "list_balance"):
        return Family.HEURISTIC
    elif solver_key in ("nsga2", "nsga3", "moead", "saga"):
        return Family.METAHEURISTIC
    elif solver_key in ("milp_eps", "cp_lex"):
        return Family.EXACT
    else:
        raise ValueError(f"Unknown solver key: {solver_key}")


def build_job_list(
    cfg: ExperimentConfig,
    instances: Sequence[WAPInstance],
    solvers: Sequence[str] | None = None,
    instance_ids: Sequence[str] | None = None,
    shuffle: bool = True,
) -> list[Job]:
    """Build the list of benchmark jobs per BENCHMARK_DESIGN.md §5.

    Rules:
    - `greedy_cost`, `list_balance`: all 15 instances, seed=None (15 + 15 = 30)
    - `milp_eps`, `cp_lex`:
      - S1-S5, M1-M5 (10 instances): seed=None (10 + 10 = 20)
      - L1-L5 (5 instances): if not cfg.exact_on_large, marked is_not_run=True,
        not_run_reason="exact_on_large=false" (5 + 5 = 10 NOT_RUN records)
    - `nsga2`, `nsga3`, `moead`, `saga`: all 15 instances, seeds in cfg.seeds
      (4 * 15 * 3 = 180)
    - Total canonical records: 230 executed + 10 NOT_RUN = 240 records.

    Parameters
    ----------
    cfg : ExperimentConfig
    instances : Sequence[WAPInstance]
    solvers : Sequence[str] | None
        Filter to subset of solvers if specified.
    instance_ids : Sequence[str] | None
        Filter to subset of instance IDs if specified.
    shuffle : bool
        If True, deterministically shuffles executable jobs using cfg.job_order_seed.

    Returns
    -------
    list[Job]
        Full job list.
    """
    selected_solvers = list(solvers) if solvers is not None else list(SOLVER_KEYS)
    inst_map = {inst.id: inst for inst in instances}
    if instance_ids is not None:
        target_inst_ids = [iid for iid in instance_ids if iid in inst_map]
    else:
        target_inst_ids = [inst.id for inst in instances]

    jobs: list[Job] = []

    for inst_id in target_inst_ids:
        inst = inst_map[inst_id]
        is_large = inst.regime == "large"

        for s_key in selected_solvers:
            fam = get_solver_family(s_key)

            if fam == Family.HEURISTIC:
                jobs.append(
                    Job(
                        instance_id=inst_id,
                        solver=s_key,
                        family=fam,
                        seed=None,
                    )
                )
            elif fam == Family.EXACT:
                if is_large and not cfg.exact_on_large:
                    jobs.append(
                        Job(
                            instance_id=inst_id,
                            solver=s_key,
                            family=fam,
                            seed=None,
                            is_not_run=True,
                            not_run_reason="exact_on_large=false",
                        )
                    )
                else:
                    jobs.append(
                        Job(
                            instance_id=inst_id,
                            solver=s_key,
                            family=fam,
                            seed=None,
                        )
                    )
            elif fam == Family.METAHEURISTIC:
                for seed in cfg.stochastic_seeds:
                    jobs.append(
                        Job(
                            instance_id=inst_id,
                            solver=s_key,
                            family=fam,
                            seed=seed,
                        )
                    )

    if shuffle:
        # Deterministic shuffle using cfg.job_order_seed (IN-07)
        # We sort first to guarantee identical starting order across platforms
        jobs.sort(key=lambda j: (j.instance_id, j.solver, -1 if j.seed is None else j.seed))
        rng = random.Random(cfg.job_order_seed)
        rng.shuffle(jobs)

    return jobs

