"""Shared metaheuristic components.

See ALGORITHM_DESIGN.md §1 and §5.1–5.2.
Contains:
- WAPProblem: pymoo Problem wrapping WAP objectives with constraint handling.
- decode_population: genotype → bool (n, m) with availability mask and capacity repair.
- make_operators: SBX + PolynomialMutation factory with correct prob_var.
- ArchiveCallback: pymoo Callback collecting feasible population members into Archive.
- RunningNormalizer: online ideal/nadir tracker for MOEA/D and SA-GA.
- better: feasibility-first comparison for MOEA/D and SA-GA.
"""

from __future__ import annotations

import time

import numpy as np
from pymoo.core.callback import Callback
from pymoo.core.problem import Problem
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PolynomialMutation
from pymoo.operators.sampling.rnd import FloatRandomSampling

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate_batch
from benchzero.pareto.archive import Archive


# ---------------------------------------------------------------------------
# Decoding and repair — ALGORITHM_DESIGN §1.1
# ---------------------------------------------------------------------------


def decode_single(x_row: np.ndarray, instance: WAPInstance) -> np.ndarray:
    """Decode a single genotype vector into a bool (n, m) assignment matrix.

    Steps per ALGORITHM_DESIGN §1.1:
    1. Threshold at 0.5 AND availability mask.
    2. Repair capacity violations (drop shortest-duration assigned task first).

    Parameters
    ----------
    x_row : np.ndarray, shape (n*m,)
    instance : WAPInstance

    Returns
    -------
    np.ndarray, shape (n, m), dtype bool
    """
    n, m = instance.n, instance.m
    X = (x_row.reshape(n, m) >= 0.5) & instance.availability

    # Repair capacity violations: for each overloaded worker,
    # drop assigned tasks sorted by (h[j] ascending, j ascending)
    loads = X.astype(np.float64) @ instance.duration
    for i in range(n):
        if loads[i] <= instance.capacity[i]:
            continue
        assigned = np.where(X[i])[0]
        # Sort by (duration ascending, j ascending)
        order = sorted(assigned, key=lambda j: (float(instance.duration[j]), j))
        for j in order:
            if loads[i] <= instance.capacity[i]:
                break
            X[i, j] = False
            loads[i] -= instance.duration[j]

    return X


def decode_population(x: np.ndarray, instance: WAPInstance) -> np.ndarray:
    """Decode a population of genotype vectors into bool (P, n, m) assignment matrices.

    Parameters
    ----------
    x : np.ndarray, shape (P, n*m)
    instance : WAPInstance

    Returns
    -------
    np.ndarray, shape (P, n, m), dtype bool
    """
    P = x.shape[0]
    n, m = instance.n, instance.m
    result = np.empty((P, n, m), dtype=bool)
    for p in range(P):
        result[p] = decode_single(x[p], instance)
    return result


# ---------------------------------------------------------------------------
# WAPProblem — ALGORITHM_DESIGN §5.1
# ---------------------------------------------------------------------------


class DummyBoxProblem(Problem):
    """Simple box-constrained problem for pymoo operator evaluation."""

    def __init__(self, n_var: int):
        super().__init__(n_var=n_var, xl=0.0, xu=1.0)


class WAPProblem(Problem):
    """pymoo Problem wrapping the WAP multi-objective optimization.

    n_var = n*m, xl = 0, xu = 1, n_obj = 3, n_ieq_constr = 1.
    _evaluate decodes, calls evaluate_batch, sets F = f[:, :3], G = (f4 - feas_tol).
    """

    def __init__(self, instance: WAPInstance, cfg: ExperimentConfig):
        self.instance = instance
        self.cfg = cfg
        self._eval_count = 0
        n_var = instance.n * instance.m
        super().__init__(
            n_var=n_var,
            n_obj=3,
            n_ieq_constr=1,
            xl=0.0,
            xu=1.0,
            type_var=float,
        )

    def _evaluate(self, x: np.ndarray, out: dict, *args, **kwargs):
        Xs = decode_population(x, self.instance)
        F4 = evaluate_batch(self.instance, Xs, lam=self.cfg.lambda_penalty)
        out["F"] = F4[:, :3]
        out["G"] = (F4[:, 3] - self.cfg.feas_tol)[:, None]
        self._eval_count += x.shape[0]


# ---------------------------------------------------------------------------
# Operator factory — ALGORITHM_DESIGN §1.5
# ---------------------------------------------------------------------------


def make_operators(cfg: ExperimentConfig, n_var: int):
    """Create SBX crossover and PolynomialMutation with correct prob_var.

    Per ALGORITHM_DESIGN §1.5:
    - SBX(prob=sbx_pc, eta=sbx_eta): per-variable exchange prob 0.5 (pymoo default).
    - PolynomialMutation(prob=1.0, prob_var=1/L, eta=pm_eta).

    Parameters
    ----------
    cfg : ExperimentConfig
    n_var : int
        Number of decision variables (n * m).

    Returns
    -------
    tuple[SBX, PolynomialMutation, FloatRandomSampling]
    """
    crossover = SBX(prob=cfg.sbx_pc, eta=cfg.sbx_eta)
    mutation = PolynomialMutation(prob=1.0, prob_var=1.0 / n_var, eta=cfg.pm_eta)
    sampling = FloatRandomSampling()
    return crossover, mutation, sampling


# ---------------------------------------------------------------------------
# ArchiveCallback — ALGORITHM_DESIGN §5.2
# ---------------------------------------------------------------------------


class ArchiveCallback(Callback):
    """pymoo Callback collecting feasible population members into an Archive.

    Every time the algorithm notifies (after each generation), feasible members
    of the current population (CV = 0) are decoded and their (f1, f2, f3) and
    bit-packed X are passed to Archive.update().
    """

    def __init__(self, instance: WAPInstance, cfg: ExperimentConfig):
        super().__init__()
        self.instance = instance
        self.cfg = cfg
        self.archive = Archive(dim=3)
        self.generations = 0
        self.final_pop_feasible_fraction = 0.0

    def notify(self, algorithm):
        pop = algorithm.pop
        if pop is None or len(pop) == 0:
            return

        self.generations += 1

        x = pop.get("X")
        F = pop.get("F")
        G = pop.get("G")

        if x is None or F is None or G is None:
            return

        # Feasible mask: G <= 0 (constraint satisfied)
        G_flat = G.ravel() if G.ndim == 2 and G.shape[1] == 1 else G
        feasible_mask = G_flat <= 0.0
        n_feasible = int(np.sum(feasible_mask))
        self.final_pop_feasible_fraction = float(n_feasible / len(pop))

        if n_feasible == 0:
            return

        x_feas = x[feasible_mask]
        F3_feas = F[feasible_mask]  # (f1, f2, f3)

        # Decode feasible genotypes to bool matrices for packbits
        Xs_feas = decode_population(x_feas, self.instance)

        # Pack bool matrices as payload
        payloads = []
        for i in range(len(Xs_feas)):
            payloads.append(np.packbits(Xs_feas[i].ravel()))

        self.archive.update(F3_feas, payloads)

    def get_archive_Xs(self) -> list[np.ndarray]:
        """Decode archive payloads back to bool (n, m) matrices."""
        n, m = self.instance.n, self.instance.m
        total_bits = n * m
        result = []
        for payload in self.archive.payload:
            bits = np.unpackbits(payload)[:total_bits]
            X = bits.reshape(n, m).astype(bool)
            result.append(X)
        return result


# ---------------------------------------------------------------------------
# RunningNormalizer — ALGORITHM_DESIGN §1.3
# ---------------------------------------------------------------------------


class RunningNormalizer:
    """Online ideal/nadir tracker for Tchebycheff decomposition.

    See ALGORITHM_DESIGN §1.3.
    """

    def __init__(self, n_obj: int = 3):
        self.n_obj = n_obj
        self.ideal = np.full(n_obj, np.inf, dtype=np.float64)
        self.nadir = np.full(n_obj, -np.inf, dtype=np.float64)

    @property
    def scale(self) -> np.ndarray:
        """Return max(nadir - ideal, 1e-12) per ALGORITHM_DESIGN §1.3."""
        return np.maximum(self.nadir - self.ideal, 1e-12)

    def update_ideal(self, F3_rows: np.ndarray):
        """Update ideal from observed F3 (may include infeasible)."""
        F3 = np.asarray(F3_rows, dtype=np.float64)
        if F3.ndim == 1:
            F3 = F3.reshape(1, -1)
        if len(F3) == 0:
            return
        self.ideal = np.minimum(self.ideal, F3.min(axis=0))

    def update_nadir(self, pop_F3: np.ndarray, feasible_mask: np.ndarray | None = None):
        """Update nadir from population F3.

        Uses feasible members if any, otherwise all members.
        Called once per generation/sweep.
        """
        F3 = np.asarray(pop_F3, dtype=np.float64)
        if feasible_mask is not None and np.any(feasible_mask):
            base = F3[feasible_mask]
        else:
            base = F3
        if len(base) > 0:
            self.nadir = base.max(axis=0)

    def tchebycheff(self, f3_vec: np.ndarray, w: np.ndarray) -> float:
        """Tchebycheff scalarization per ALGORITHM_DESIGN §1.3.

        tcheby(f3vec, w) = max_k  w_k * (f3vec_k - ideal_k) / scale_k
        Weights with zero components are replaced by 1e-6 for scalarization only.
        """
        w_scalar = np.where(w < 1e-6, 1e-6, w)
        return float(np.max(w_scalar * (f3_vec - self.ideal) / self.scale))


# ---------------------------------------------------------------------------
# Feasibility-first comparison — ALGORITHM_DESIGN §1.2
# ---------------------------------------------------------------------------


def better(
    child_F3: np.ndarray,
    child_cv: float,
    current_F3: np.ndarray,
    current_cv: float,
    w: np.ndarray,
    normalizer: RunningNormalizer,
) -> bool:
    """Feasibility-first comparison for MOEA/D and SA-GA.

    Per ALGORITHM_DESIGN §5.5:
    - If cv_child < cv_current: True (child is more feasible).
    - If cv_child > cv_current: False.
    - Both feasible/equal CV: tcheby(child) <= tcheby(current).
    """
    if child_cv < current_cv:
        return True
    if child_cv > current_cv:
        return False
    return normalizer.tchebycheff(child_F3, w) <= normalizer.tchebycheff(current_F3, w)

