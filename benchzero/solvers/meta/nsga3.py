"""NSGA-III metaheuristic solver.

See ALGORITHM_DESIGN.md §5.4.
pymoo NSGA3 with Das-Dennis reference directions (p=6 -> 28 directions),
correct operators, evaluation-count termination, wall-clock time cap,
and feasible-only archive output.
"""

from __future__ import annotations

import random
import time

import numpy as np
import pymoo
from pymoo.algorithms.moo.nsga3 import NSGA3
from pymoo.optimize import minimize
from pymoo.termination.collection import TerminationCollection
from pymoo.termination.max_eval import MaximumFunctionCallTermination
from pymoo.termination.max_time import TimeBasedTermination
from pymoo.util.ref_dirs import get_reference_directions

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import Family, RawSolve, RunStatus, SolverAdapter
from benchzero.solvers.meta.common import (
    ArchiveCallback,
    WAPProblem,
    make_operators,
)


class NSGA3Solver(SolverAdapter):
    """NSGA-III solver using reference directions and feasible archive."""

    key = "nsga3"
    display_name = "NSGA-III"
    family = Family.METAHEURISTIC

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        cfg = self.cfg
        n_var = instance.n * instance.m
        E = cfg.meta_max_evaluations
        pop_size = cfg.meta_population

        # Seed per ALGORITHM_DESIGN §1.5a
        np.random.seed(seed)
        random.seed(seed)

        problem = WAPProblem(instance, cfg)
        crossover, mutation, sampling = make_operators(cfg, n_var)
        callback = ArchiveCallback(instance, cfg)

        ref_dirs = get_reference_directions(
            "das-dennis", 3, n_partitions=cfg.das_dennis_partitions
        )

        algorithm = NSGA3(
            ref_dirs=ref_dirs,
            pop_size=pop_size,
            sampling=sampling,
            crossover=crossover,
            mutation=mutation,
            eliminate_duplicates=True,
        )

        termination = TerminationCollection(
            MaximumFunctionCallTermination(E),
            TimeBasedTermination(budget_s),
        )

        t0 = time.perf_counter()

        result = minimize(
            problem,
            algorithm,
            termination=termination,
            seed=seed,
            verbose=False,
            callback=callback,
        )

        elapsed = time.perf_counter() - t0

        evaluations = problem._eval_count
        stopped_by_time = elapsed >= budget_s

        if stopped_by_time:
            termination_reason = "time_cap"
            status = RunStatus.TIME_LIMIT
        elif callback.archive.size == 0:
            termination_reason = "eval_budget"
            status = RunStatus.NO_FEASIBLE_FOUND
        else:
            termination_reason = "eval_budget"
            status = RunStatus.COMPLETED

        Xs = callback.get_archive_Xs()

        metadata = {
            "population": pop_size,
            "E": E,
            "final_population_feasible_fraction": callback.final_pop_feasible_fraction,
            "archive_size": callback.archive.size,
            "generations_completed": callback.generations,
            "pymoo_version": pymoo.__version__,
        }

        return RawSolve(
            X=Xs,
            status=status,
            evaluations=evaluations,
            termination_reason=termination_reason,
            metadata=metadata,
        )

