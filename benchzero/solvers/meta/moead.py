"""MOEA/D metaheuristic solver using Tchebycheff decomposition (4D).

See ALGORITHM_DESIGN.md §5.5 and Phase 2 Decisions F1, F5.B, A4, A5:
- N = 100 4D Riesz s-energy reference directions (or config ref_dirs_method)
- T = moead_neighbours = 15
- delta = moead_prob_neighbor_mating = 0.9
- n_r = moead_nr = 2
- Exact evaluation count E stop check precedes every child.
- Feasibility-first replacement rule (better).
- 4D feasible archive with penalized f4 > 0 fallback when no feasible solution exists.
"""

from __future__ import annotations

import random
import time

import numpy as np
import pymoo
from pymoo.core.population import Population

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate, evaluate_batch
from benchzero.solvers.base import Family, RawSolve, RunStatus, SolverAdapter
from benchzero.solvers.meta.common import (
    DummyBoxProblem,
    FeasibleFallbackArchive,
    RunningNormalizer,
    better,
    decode_population,
    decode_single,
    get_meta_init_settings,
    make_operators,
    make_ref_dirs,
    sample_initial_vectors,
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
        n_obj = cfg.n_obj

        # Reference directions W (default N = 100 in 4D)
        W = make_ref_dirs(cfg)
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
        pop_x = sample_initial_vectors(cfg, instance, N, rng)
        pop_X_dec = decode_population(pop_x, instance)
        pop_F4 = evaluate_batch(instance, pop_X_dec, lam=cfg.lambda_penalty)
        evaluations = N

        pop_F = pop_F4[:, :n_obj]
        pop_G = pop_F4[:, 3] - cfg.feas_tol
        pop_cv = np.maximum(pop_G, 0.0)

        normalizer = RunningNormalizer(n_obj=n_obj)
        normalizer.update_ideal(pop_F)

        feasible_mask = pop_G <= 0.0
        normalizer.update_nadir(pop_F, feasible_mask)

        archive = FeasibleFallbackArchive(instance, dim=n_obj)
        archive.update(pop_F, pop_X_dec, feasible_mask)

        t0 = time.perf_counter()
        generations_completed = 0
        stopped_by_time = False

        while evaluations < E:
            elapsed = time.perf_counter() - t0
            if elapsed >= budget_s:
                stopped_by_time = True
                break

            buffer_F: list[np.ndarray] = []
            buffer_X: list[np.ndarray] = []
            buffer_feas: list[bool] = []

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

                child_F = child_F4[:n_obj]
                child_G = child_F4[3] - cfg.feas_tol
                child_cv = max(float(child_G), 0.0)

                normalizer.update_ideal(child_F)

                buffer_F.append(child_F)
                buffer_X.append(child_X_dec)
                buffer_feas.append(bool(child_G <= 0.0))

                # Replacement step
                replaced = 0
                for k in rng.permutation(pool):
                    if better(
                        child_F, child_cv, pop_F[k], pop_cv[k], W[k], normalizer
                    ):
                        pop_x[k] = child_x_vec
                        pop_F[k] = child_F
                        pop_cv[k] = child_cv
                        pop_G[k] = child_G
                        replaced += 1
                    if replaced == n_r:
                        break

            if buffer_F:
                archive.update(
                    np.array(buffer_F),
                    buffer_X,
                    np.array(buffer_feas, dtype=bool),
                )

            feasible_mask = pop_G <= 0.0
            normalizer.update_nadir(pop_F, feasible_mask)
            generations_completed += 1

        # Final status derivation
        if stopped_by_time:
            termination_reason = "time_cap"
            status = RunStatus.TIME_LIMIT
        elif not archive.has_feasible:
            termination_reason = "eval_budget"
            status = RunStatus.NO_FEASIBLE_FOUND
        else:
            termination_reason = "eval_budget"
            status = RunStatus.COMPLETED

        # Decode active archive payloads
        Xs = archive.get_Xs()

        final_feas_frac = float(np.mean(pop_G <= 0.0))

        init_mode, sparse_scale = get_meta_init_settings(cfg)
        metadata = {
            "population": N,
            "E": E,
            "meta_init_mode": init_mode,
            "sparse_scale": sparse_scale if init_mode == "sparse" else None,
            "final_population_feasible_fraction": final_feas_frac,
            "archive_size": archive.size,
            "has_feasible": archive.has_feasible,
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

