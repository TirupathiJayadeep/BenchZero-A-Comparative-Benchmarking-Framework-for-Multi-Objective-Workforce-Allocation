"""SA-GA hybrid metaheuristic solver.

See ALGORITHM_DESIGN.md §5.6 and DECISION_REGISTER.md D13, D16.
Hybrid of genetic algorithm operators and simulated annealing acceptance:
- Population P = meta_population (100)
- Cyclical Das-Dennis weight vectors: w_i = W[i mod 28]
- Temperature schedule: T_g = saga_T0 * (saga_alpha ** g)
- Feasibility-first + Metropolis acceptance
- Exact evaluation count termination
- Feasible-only archive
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
    decode_population,
    decode_single,
    make_operators,
)


class SAGASolver(SolverAdapter):
    """SA-GA hybrid solver with Simulated Annealing acceptance."""

    key = "saga"
    display_name = "SA-GA"
    family = Family.METAHEURISTIC

    def __init__(self, cfg: ExperimentConfig):
        super().__init__(cfg)

    def _solve(
        self, instance: WAPInstance, budget_s: float, seed: int | None
    ) -> RawSolve:
        cfg = self.cfg
        n_var = instance.n * instance.m
        E = cfg.meta_max_evaluations
        P = cfg.meta_population

        # Reference directions W: N = 28 for p=6
        W = get_reference_directions(
            "das-dennis", 3, n_partitions=cfg.das_dennis_partitions
        )
        N_weights = len(W)

        # Seed RNG
        rng = np.random.default_rng(seed)
        np.random.seed(seed)
        random.seed(seed)

        sbx, pm, _ = make_operators(cfg, n_var)
        dummy_problem = DummyBoxProblem(n_var)

        # Initial population of size P
        pop_x = rng.uniform(0.0, 1.0, size=(P, n_var))
        pop_X_dec = decode_population(pop_x, instance)
        pop_F4 = evaluate_batch(instance, pop_X_dec, lam=cfg.lambda_penalty)
        evaluations = P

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
        g = 0
        stopped_by_time = False

        while evaluations < E:
            elapsed = time.perf_counter() - t0
            if elapsed >= budget_s:
                stopped_by_time = True
                break

            T = cfg.saga_T0 * (cfg.saga_alpha ** g)

            buffer_F3: list[np.ndarray] = []
            buffer_payloads: list[np.ndarray] = []

            for i in range(P):
                elapsed = time.perf_counter() - t0
                if evaluations >= E or elapsed >= budget_s:
                    if elapsed >= budget_s:
                        stopped_by_time = True
                    break

                # Random partner distinct from i
                choices = [idx for idx in range(P) if idx != i]
                j = int(rng.choice(choices))

                # Offspring generation: SBX + PM
                p_pop = Population.new("X", np.vstack([pop_x[i], pop_x[j]]))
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

                # Weight for individual i
                w_i = W[i % N_weights]

                # SA acceptance rule
                cv_i = pop_cv[i]
                if child_cv < cv_i:
                    accept = True
                elif child_cv > cv_i:
                    accept = False
                else:
                    delta = normalizer.tchebycheff(
                        child_F3, w_i
                    ) - normalizer.tchebycheff(pop_F3[i], w_i)
                    if delta <= 0.0:
                        accept = True
                    elif T < 1e-300:
                        accept = False
                    else:
                        prob = np.exp(-delta / T)
                        accept = bool(rng.random() < prob)

                if accept:
                    pop_x[i] = child_x_vec
                    pop_F3[i] = child_F3
                    pop_cv[i] = child_cv
                    pop_G[i] = child_G

            if buffer_F3:
                archive.update(np.array(buffer_F3), buffer_payloads)

            feasible_mask = pop_G <= 0.0
            normalizer.update_nadir(pop_F3, feasible_mask)
            g += 1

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
            "population": P,
            "E": E,
            "final_population_feasible_fraction": final_feas_frac,
            "archive_size": archive.size,
            "generations_completed": g,
            "pymoo_version": pymoo.__version__,
        }

        return RawSolve(
            X=Xs,
            status=status,
            evaluations=evaluations,
            termination_reason=termination_reason,
            metadata=metadata,
        )

