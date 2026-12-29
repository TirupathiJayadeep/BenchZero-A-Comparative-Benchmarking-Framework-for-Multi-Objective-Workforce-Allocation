"""Shared metaheuristic components (4-objective formulation).

See ALGORITHM_DESIGN.md §1, §5.1–5.2, and Phase 2 Decisions F1, F5.B, A4, A5.
Contains:
- decode_single / decode_population: threshold + availability mask (no capacity repair per A4).
- WAPProblem: pymoo Problem wrapping all 4 objectives F=(f1,f2,f3,f4) and G=(f4 - feas_tol).
- make_operators: SBX + PolynomialMutation factory with correct prob_var.
- make_ref_dirs: 4D reference direction factory (Riesz s-energy N=100 or Das-Dennis).
- FeasibleFallbackArchive / ArchiveCallback: feasible 4D archive with f4 > 0 fallback.
- RunningNormalizer: online ideal/nadir tracker in 4D for MOEA/D and SA-GA.
- better: feasibility-first comparison for MOEA/D and SA-GA.
"""

from __future__ import annotations

import numpy as np
from pymoo.core.callback import Callback
from pymoo.core.problem import Problem
from pymoo.core.sampling import Sampling
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PolynomialMutation
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.util.ref_dirs import get_reference_directions

from benchzero.config import ExperimentConfig
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import evaluate_batch
from benchzero.pareto.archive import Archive


# ---------------------------------------------------------------------------
# Decoding — A4 (threshold + availability mask; f4 penalizes capacity/staffing)
# ---------------------------------------------------------------------------


def decode_single(x_row: np.ndarray, instance: WAPInstance) -> np.ndarray:
    """Decode a single genotype vector into a bool (n, m) assignment matrix.

    Applies threshold at 0.5 and hard availability mask without capacity repair
    per Author Decision A4 so f4 = U + lambda * V operates natively in 4D search.
    """
    n, m = instance.n, instance.m
    return (x_row.reshape(n, m) >= 0.5) & instance.availability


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
    """pymoo Problem wrapping the 4-objective WAP optimization.

    n_var = n*m, xl = 0, xu = 1, n_obj = cfg.n_obj (4), n_ieq_constr = 1.
    _evaluate decodes, calls evaluate_batch, sets F = F4[:, :n_obj], G = (f4 - feas_tol).
    """

    def __init__(self, instance: WAPInstance, cfg: ExperimentConfig):
        self.instance = instance
        self.cfg = cfg
        self._eval_count = 0
        n_var = instance.n * instance.m
        super().__init__(
            n_var=n_var,
            n_obj=cfg.n_obj,
            n_ieq_constr=1,
            xl=0.0,
            xu=1.0,
            type_var=float,
        )

    def _evaluate(self, x: np.ndarray, out: dict, *args, **kwargs):
        Xs = decode_population(x, self.instance)
        F4 = evaluate_batch(self.instance, Xs, lam=self.cfg.lambda_penalty)
        out["F"] = F4[:, : self.cfg.n_obj]
        out["G"] = (F4[:, 3] - self.cfg.feas_tol)[:, None]
        self._eval_count += x.shape[0]


# ---------------------------------------------------------------------------
# Operator factory — ALGORITHM_DESIGN §1.5
# ---------------------------------------------------------------------------


def get_meta_init_settings(cfg: ExperimentConfig) -> tuple[str, float]:
    """Return (meta_init_mode, sparse_scale) from cfg.profiles['ablation'] or defaults."""
    ablation = cfg.profiles.get("ablation", {}) if isinstance(cfg.profiles, dict) else {}
    mode = str(ablation.get("meta_init_mode", "uniform"))
    scale = float(ablation.get("sparse_scale", 1.0))
    return mode, scale


def compute_sparse_init_prob(instance: WAPInstance, scale: float = 1.0) -> float:
    """Derive per-instance activation probability p0 from staffing demand & availability.

    p0 = min(0.5, scale * sum(r_j) / max(1, sum(A_ij))).
    With scale=1.0, expected active eligible entries equals total required staffing sum(r_j).
    """
    avail_pairs = max(1, int(np.sum(instance.availability)))
    total_staffing = float(np.sum(instance.staffing))
    return float(min(0.5, max(0.0, scale * (total_staffing / avail_pairs))))


def sample_initial_vectors(
    cfg: ExperimentConfig,
    instance: WAPInstance,
    pop_size: int,
    rng: np.random.Generator | np.random.RandomState,
) -> np.ndarray:
    """Sample initial continuous genotype matrix (pop_size, n * m) in [0, 1].

    Default 'uniform' reproduces FloatRandomSampling exactly via rng.uniform/random.
    Ablation 'sparse' sets available (i,j) active with probability p0 into [0.5, 1.0]
    and all inactive/unavailable coordinates strictly below threshold into [0.0, 0.5 - 1e-9].
    """
    n, m = instance.n, instance.m
    n_var = n * m
    mode, scale = get_meta_init_settings(cfg)
    if mode != "sparse":
        if hasattr(rng, "uniform"):
            return rng.uniform(0.0, 1.0, size=(pop_size, n_var))
        return rng.random((pop_size, n_var))

    p0 = compute_sparse_init_prob(instance, scale=scale)
    u_sel = rng.random((pop_size, n, m))
    u_val = rng.random((pop_size, n, m))
    active = (u_sel < p0) & instance.availability[np.newaxis, :, :]
    inactive_hi = 0.5 - 1e-9
    x_mat = np.where(active, 0.5 + 0.5 * u_val, inactive_hi * u_val)
    return x_mat.reshape(pop_size, n_var)


class SparseRandomSampling(Sampling):
    """Pure sparse random sampling for pymoo without heuristic seeding or repair."""

    def __init__(self, cfg: ExperimentConfig, instance: WAPInstance):
        super().__init__()
        self.cfg = cfg
        self.instance = instance

    def _do(self, problem, n_samples: int, *args, random_state=None, **kwargs) -> np.ndarray:
        rng = random_state if random_state is not None else np.random.default_rng()
        return sample_initial_vectors(self.cfg, self.instance, n_samples, rng)


def make_operators(
    cfg: ExperimentConfig,
    n_var: int,
    instance: WAPInstance | None = None,
):
    """Create SBX crossover, PolynomialMutation, and configured initial Sampling.

    Per ALGORITHM_DESIGN §1.5:
    - SBX(prob=sbx_pc, eta=sbx_eta): per-variable exchange prob 0.5 (pymoo default).
    - PolynomialMutation(prob=1.0, prob_var=1/L, eta=pm_eta).
    - Sampling: FloatRandomSampling() by default; SparseRandomSampling when
      cfg.profiles['ablation']['meta_init_mode'] == 'sparse' and instance is provided.

    Parameters
    ----------
    cfg : ExperimentConfig
    n_var : int
        Number of decision variables (n * m).
    instance : WAPInstance | None
        Optional instance for sparse initialization probability derivation.

    Returns
    -------
    tuple[SBX, PolynomialMutation, Sampling]
    """
    crossover = SBX(prob=cfg.sbx_pc, eta=cfg.sbx_eta)
    mutation = PolynomialMutation(prob=1.0, prob_var=1.0 / n_var, eta=cfg.pm_eta)
    mode, _ = get_meta_init_settings(cfg)
    if mode == "sparse" and instance is not None:
        sampling = SparseRandomSampling(cfg, instance)
    else:
        sampling = FloatRandomSampling()
    return crossover, mutation, sampling


def make_ref_dirs(cfg: ExperimentConfig) -> np.ndarray:
    """Create 4D (or cfg.n_obj) reference directions per F5.B / A5."""
    if cfg.ref_dirs_method == "das-dennis":
        return get_reference_directions(
            "das-dennis",
            cfg.n_obj,
            n_partitions=cfg.das_dennis_partitions,
        )
    return get_reference_directions(
        cfg.ref_dirs_method,
        cfg.n_obj,
        n_points=cfg.moead_population,
        seed=cfg.ref_dirs_seed,
    )


# ---------------------------------------------------------------------------
# Feasible + penalized-fallback 4D archive & ArchiveCallback — A4
# ---------------------------------------------------------------------------


class FeasibleFallbackArchive:
    """4D Pareto archive retaining feasible solutions if any, else f4 > 0 fallback."""

    def __init__(self, instance: WAPInstance, dim: int = 4):
        self.instance = instance
        self.feasible = Archive(dim=dim)
        self.fallback = Archive(dim=dim)

    @property
    def has_feasible(self) -> bool:
        return self.feasible.size > 0

    @property
    def active_archive(self) -> Archive:
        return self.feasible if self.feasible.size > 0 else self.fallback

    @property
    def size(self) -> int:
        return self.active_archive.size

    def update(
        self, F: np.ndarray, Xs_dec: np.ndarray | list[np.ndarray], feasible_mask: np.ndarray
    ) -> None:
        """Insert feasible solutions into main archive, or infeasible into fallback."""
        if len(F) == 0:
            return
        if np.any(feasible_mask):
            idx = np.where(feasible_mask)[0]
            payloads = [np.packbits(Xs_dec[k].ravel()) for k in idx]
            self.feasible.update(F[idx], payloads)
        elif self.feasible.size == 0:
            payloads = [np.packbits(Xs_dec[k].ravel()) for k in range(len(F))]
            self.fallback.update(F, payloads)

    def get_Xs(self) -> list[np.ndarray]:
        """Decode active archive payloads back to bool (n, m) matrices."""
        n, m = self.instance.n, self.instance.m
        total_bits = n * m
        return [
            np.unpackbits(payload)[:total_bits].reshape(n, m).astype(bool)
            for payload in self.active_archive.payload
        ]


class ArchiveCallback(Callback):
    """pymoo Callback collecting population members into a FeasibleFallbackArchive."""

    def __init__(self, instance: WAPInstance, cfg: ExperimentConfig):
        super().__init__()
        self.instance = instance
        self.cfg = cfg
        self.archive = FeasibleFallbackArchive(instance, dim=cfg.n_obj)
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

        # Feasible mask: G <= 0 (f4 <= feas_tol)
        G_flat = G.ravel() if G.ndim == 2 and G.shape[1] == 1 else G
        feasible_mask = G_flat <= 0.0
        n_feasible = int(np.sum(feasible_mask))
        self.final_pop_feasible_fraction = float(n_feasible / len(pop))

        if n_feasible > 0:
            Xs_feas = decode_population(x[feasible_mask], self.instance)
            self.archive.update(
                F[feasible_mask],
                Xs_feas,
                np.ones(len(Xs_feas), dtype=bool),
            )
        elif not self.archive.has_feasible:
            Xs_all = decode_population(x, self.instance)
            self.archive.update(F, Xs_all, np.zeros(len(Xs_all), dtype=bool))

    def get_archive_Xs(self) -> list[np.ndarray]:
        """Decode active archive payloads back to bool (n, m) matrices."""
        return self.archive.get_Xs()


# ---------------------------------------------------------------------------
# RunningNormalizer — ALGORITHM_DESIGN §1.3 (default 4D)
# ---------------------------------------------------------------------------


class RunningNormalizer:
    """Online ideal/nadir tracker for Tchebycheff decomposition."""

    def __init__(self, n_obj: int = 4):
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

