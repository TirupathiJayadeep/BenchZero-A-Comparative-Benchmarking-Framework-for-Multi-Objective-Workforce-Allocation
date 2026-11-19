"""MOEA/D metaheuristic solver using Tchebycheff decomposition.

See ALGORITHM_DESIGN.md §5.5 and DECISION_REGISTER.md D6, D13, D16.
Custom implementation matching exact evaluation accounting and constraint handling:
- N = 28 Das-Dennis reference directions (p=6)
- T = moead_neighbours = 15
- delta = moead_prob_neighbor_mating = 0.9
- n_r = moead_nr = 2
- Exact evaluation count E stop check precedes every child.
- Feasibility-first replacement rule (better).
- Feasible-only archive.
"""

from __future__ import annotations

import random
import time

import numpy as np
import pymoo
from pymoo.core.population import Population
from pymoo.util.ref_dirs import get_reference_directions

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate, evaluate_batch
from benchzero.pareto.archive import Archive
from benchzero.solvers.base import Family, RawSolve, RunStatus, SolverAdapter
from benchzero.solvers.meta.common import (
    DummyBoxProblem,
    RunningNormalizer,
    better,
    decode_population,
    decode_single,
    make_operators,
)


class MOEADSolver(SolverAdapter):
    """MOEA/D with Tchebycheff decomposition and constraint handling."""

    key = "moead"
    display_name = "MOEA/D"
    family = Family.METAHEURISTIC

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        cfg = self.cfg
        n_var = instance.n * instance.m
        E = cfg.meta_max_evaluations

        # Reference directions W: N = 28 for p=6
        W = get_reference_directions(
            "das-dennis", 3, n_partitions=cfg.das_dennis_partitions
        )
        N = len(W)
        T = min(cfg.moead_neighbours, N)
        delta = cfg.moead_prob_neighbor_mating
        n_r = cfg.moead_nr

        # Seed RNG
        rng = np.random.default_rng(seed)
        np.random.seed(seed)
        random.seed(seed)

        # Precompute neighborhood B[i]: indices of T closest weight vectors to W[i]
        B = np.empty((N, T), dtype=int)
        for i in range(N):
            dists = np.linalg.norm(W - W[i], axis=1)
            # argsort with stable tie-break by index
            B[i] = np.argsort(dists, kind="stable")[:T]

        sbx, pm, _ = make_operators(cfg, n_var)
        dummy_problem = DummyBoxProblem(n_var)

        # Initial population of size N
        pop_x = rng.uniform(0.0, 1.0, size=(N, n_var))
        pop_X_dec = decode_population(pop_x, instance)
        pop_F4 = evaluate_batch(instance, pop_X_dec, lam=cfg.lambda_penalty)
        evaluations = N

        pop_F3 = pop_F4[:, :3]
        pop_G = pop_F4[:, 3] - cfg.feas_tol
        pop_cv = np.maximum(pop_G, 0.0)

        normalizer = RunningNormalizer(n_obj=3)
        normalizer.update_ideal(pop_F3)

        feasible_mask = pop_G <= 0.0
        normalizer.update_nadir(pop_F3, feasible_mask)

        archive = Archive(dim=3)
        if np.any(feasible_mask):
            feas_indices = np.where(feasible_mask)[0]
            payloads = [np.packbits(pop_X_dec[k].ravel()) for k in feas_indices]
            archive.update(pop_F3[feasible_mask], payloads)

        t0 = time.perf_counter()
        generations_completed = 0
        stopped_by_time = False

        while evaluations < E:
            elapsed = time.perf_counter() - t0
            if elapsed >= budget_s:
                stopped_by_time = True
                break

            buffer_F3: list[np.ndarray] = []
            buffer_payloads: list[np.ndarray] = []

            for i in rng.permutation(N):
                elapsed = time.perf_counter() - t0
                if evaluations >= E or elapsed >= budget_s:
                    if elapsed >= budget_s:
                        stopped_by_time = True
                    break

                # Neighbor mating pool selection
                if rng.random() < delta:
                    pool = B[i]
                else:
                    pool = np.arange(N)

                # Two distinct random parents
                a, b = rng.choice(pool, size=2, replace=False)

                # Offspring generation: SBX + PM
                p_pop = Population.new("X", np.vstack([pop_x[a], pop_x[b]]))
                parents = np.array([[0, 1]])
                op_seed1 = int(rng.integers(0, 2**31 - 1))
                off = sbx.do(dummy_problem, p_pop, parents=parents, seed=op_seed1)
                child_x = off.get("X")[0:1]  # first offspring
                child_pop = Population.new("X", child_x)
                op_seed2 = int(rng.integers(0, 2**31 - 1))
                child_mut = pm.do(dummy_problem, child_pop, inplace=False, seed=op_seed2)
                child_x_vec = child_mut.get("X")[0]

                # Decode and evaluate
                child_X_dec = decode_single(child_x_vec, instance)
                child_F4 = evaluate(instance, child_X_dec, lam=cfg.lambda_penalty)
                evaluations += 1

                child_F3 = child_F4[:3]
                child_G = child_F4[3] - cfg.feas_tol
                child_cv = max(float(child_G), 0.0)

                normalizer.update_ideal(child_F3)

                if child_G <= 0.0:
                    buffer_F3.append(child_F3)
                    buffer_payloads.append(np.packbits(child_X_dec.ravel()))

                # Replacement step
                replaced = 0
                for k in rng.permutation(pool):
                    if better(
                        child_F3, child_cv, pop_F3[k], pop_cv[k], W[k], normalizer
                    ):
                        pop_x[k] = child_x_vec
                        pop_F3[k] = child_F3
                        pop_cv[k] = child_cv
                        pop_G[k] = child_G
                        replaced += 1
                    if replaced == n_r:
                        break

            if buffer_F3:
                archive.update(np.array(buffer_F3), buffer_payloads)

            feasible_mask = pop_G <= 0.0
            normalizer.update_nadir(pop_F3, feasible_mask)
            generations_completed += 1

        # Final status derivation
        if stopped_by_time:
            termination_reason = "time_cap"
            status = RunStatus.TIME_LIMIT
        elif archive.size == 0:
            termination_reason = "eval_budget"
            status = RunStatus.NO_FEASIBLE_FOUND
        else:
            termination_reason = "eval_budget"
            status = RunStatus.COMPLETED

        # Decode archive payloads
        total_bits = instance.n * instance.m
        Xs = []
        for payload in archive.payload:
            bits = np.unpackbits(payload)[:total_bits]
            X = bits.reshape(instance.n, instance.m).astype(bool)
            Xs.append(X)

        final_feas_frac = float(np.mean(pop_G <= 0.0))

        metadata = {
            "population": N,
            "E": E,
            "final_population_feasible_fraction": final_feas_frac,
            "archive_size": archive.size,
            "generations_completed": generations_completed,
            "pymoo_version": pymoo.__version__,
        }

        return RawSolve(
            X=Xs,
            status=status,
            evaluations=evaluations,
            termination_reason=termination_reason,
            metadata=metadata,
        )

