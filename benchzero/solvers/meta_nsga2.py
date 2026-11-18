"""
NSGA-II solver adapter using pymoo.

Uses real-coded random-key encoding:
  - Genotype: x ∈ [0,1]^(n·m) (continuous)
  - Decoding: X_ij = 1 if x[i*m+j] ≥ 0.5 else 0, then availability mask + repair
  - Operators: SBX (pc=0.9, eta=15), polynomial mutation (pm=1/L, eta=20)

Constraint-domination is handled via pymoo's constraint handling.
Only feasible solutions (f4=0) are returned in the final non-dominated set.
"""

from __future__ import annotations

import time
from typing import Optional

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.core.result import Result
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PolynomialMutation
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize
from pymoo.termination.default import DefaultMultiObjectiveTermination

from benchzero.instance.instance import WAPInstance
from benchzero.solvers.base import SolverAdapter, ParetoSet
from benchzero.config import META_POP, META_GEN, SBX_PC, SBX_ETA, PM_ETA


class WAPProblem(Problem):
    """pymoo Problem wrapping the workforce allocation objectives.

    Uses 3 objectives (f1, f2, f3) for optimization, with f4 as a constraint.
    Real-coded random keys are decoded into binary assignment matrices.
    """

    def __init__(self, instance: WAPInstance):
        self.instance = instance
        n_var = instance.n * instance.m
        super().__init__(
            n_var=n_var,
            n_obj=3,       # f1, f2, f3 (indicator space)
            n_ieq_constr=1, # f4 ≤ 0 (feasibility)
            xl=0.0,
            xu=1.0,
            type_var=float,
        )

    def _evaluate(self, x: np.ndarray, out: dict, *args, **kwargs):
        """Evaluate a population of real-coded random keys.

        Parameters
        ----------
        x : np.ndarray, shape (pop_size, n_var)
        """
        from benchzero.instance.objectives import evaluate_batch

        pop_size = x.shape[0]
        inst = self.instance

        # Decode: threshold + availability mask + repair
        Xs = self._decode_batch(x)

        # Evaluate all 4 objectives
        F4 = evaluate_batch(inst, Xs)  # (pop_size, 4)

        out["F"] = F4[:, :3]            # f1, f2, f3
        out["G"] = F4[:, 3:4]           # f4 as inequality constraint (≤ 0 means feasible)

    def _decode_batch(self, x: np.ndarray) -> np.ndarray:
        """Decode real-coded random keys into binary assignment matrices.

        Steps:
        1. Threshold at 0.5
        2. Apply availability mask
        3. Repair capacity violations

        Parameters
        ----------
        x : np.ndarray, shape (pop_size, n*m)

        Returns
        -------
        np.ndarray, shape (pop_size, n, m)
        """
        inst = self.instance
        pop_size = x.shape[0]

        # Reshape to (pop, n, m) and threshold
        X = (x.reshape(pop_size, inst.n, inst.m) >= 0.5).astype(float)

        # Apply availability mask
        X *= inst.availability[np.newaxis, :, :]

        # Repair capacity violations
        for p in range(pop_size):
            self._repair_capacity(X[p])

        return X

    def _repair_capacity(self, X: np.ndarray):
        """Repair a single solution's capacity violations in-place.

        Drops assignments greedily from overloaded workers,
        removing the shortest-duration task first (least disruption).
        """
        inst = self.instance
        loads = X @ inst.duration  # (n,)

        overloaded = np.where(loads > inst.capacity)[0]
        for i in overloaded:
            assigned_tasks = np.where(X[i] > 0)[0]
            # Sort by duration ascending (drop shortest first)
            task_order = assigned_tasks[np.argsort(inst.duration[assigned_tasks])]

            for j in task_order:
                if loads[i] <= inst.capacity[i]:
                    break
                X[i, j] = 0.0
                loads[i] -= inst.duration[j]

    def decode_single(self, x: np.ndarray) -> np.ndarray:
        """Decode a single genotype vector."""
        return self._decode_batch(x.reshape(1, -1))[0]


class NSGA2Solver(SolverAdapter):
    """NSGA-II solver using pymoo with real-coded random keys."""

    @property
    def name(self) -> str:
        return "NSGA-II"

    @property
    def family(self) -> str:
        return "metaheuristic"

    def solve(self, instance: WAPInstance, budget_seconds: float,
              seed: Optional[int] = None) -> ParetoSet:
        t0 = time.perf_counter()

        problem = WAPProblem(instance)
        L = instance.n * instance.m

        algorithm = NSGA2(
            pop_size=META_POP,
            sampling=FloatRandomSampling(),
            crossover=SBX(prob=SBX_PC, eta=SBX_ETA),
            mutation=PolynomialMutation(prob=1.0 / L, eta=PM_ETA),
        )

        termination = DefaultMultiObjectiveTermination(
            n_max_gen=META_GEN,
            period=20,
        )

        result: Result = minimize(
            problem,
            algorithm,
            termination=termination,
            seed=seed,
            verbose=False,
        )

        runtime = time.perf_counter() - t0

        # Extract decision matrices from the result
        Xs = []
        if result.X is not None:
            for x in result.X:
                X = problem.decode_single(x)
                Xs.append(X)

        n_evals = result.algorithm.evaluator.n_eval if result.algorithm else 0

        return self.make_result(
            instance=instance,
            Xs=Xs,
            status="completed" if runtime <= budget_seconds else "timeout",
            runtime=runtime,
            evaluations=int(n_evals),
            notes=f"NSGA-II, pop={META_POP}, gen={META_GEN}",
        )
