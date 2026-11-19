"""Operator semantics tests.

Test IDs: SV-20, SV-21, SV-22, SV-23, SV-24.
See ALGORITHM_DESIGN.md §1.5 and TESTING_STRATEGY.md §4.3.
Guards against the known pymoo prob / prob_var misuse.
"""

from __future__ import annotations

import numpy as np
import pytest
from pymoo.core.population import Population
from pymoo.core.problem import Problem
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PolynomialMutation

from benchzero.config import ExperimentConfig
from benchzero.solvers.meta.common import make_operators
from benchzero.solvers.registry import make_solver


class DummyBoxProblem(Problem):
    def __init__(self, n_var: int):
        super().__init__(n_var=n_var, xl=0.0, xu=1.0)


def test_sv20_polynomial_mutation_prob_var():
    """SV-20: PolynomialMutation(prob=1.0, prob_var=1/L, eta=20):
    mean number of changed variables per individual in [0.8, 1.2].
    """
    L = 1000
    n_ind = 2000
    problem = DummyBoxProblem(L)

    rng = np.random.default_rng(42)
    X_init = rng.uniform(0.0, 1.0, size=(n_ind, L))
    pop = Population.new("X", X_init.copy())

    pm = PolynomialMutation(prob=1.0, prob_var=1.0 / L, eta=20.0)
    # Use inplace=False to ensure population is copied and modified
    mutated_pop = pm.do(problem, pop, inplace=False)
    X_mut = mutated_pop.get("X")

    diff = X_mut != X_init
    mean_changed = float(np.mean(np.sum(diff, axis=1)))
    assert 0.8 <= mean_changed <= 1.2, f"Expected mean changed in [0.8, 1.2], got {mean_changed}"


def test_sv21_polynomial_mutation_negative_control():
    """SV-21: Negative control: PolynomialMutation(prob=1/L, eta=20) (the old defect):
    fraction of individuals changed < 0.05.
    Proves the test detects the defect.
    """
    L = 1000
    n_ind = 2000
    problem = DummyBoxProblem(L)

    rng = np.random.default_rng(42)
    X_init = rng.uniform(0.0, 1.0, size=(n_ind, L))
    pop = Population.new("X", X_init.copy())

    # Buggy setup: prob = 1/L, prob_var left default or unset
    pm_buggy = PolynomialMutation(prob=1.0 / L, eta=20.0)
    mutated_pop = pm_buggy.do(problem, pop, inplace=False)
    X_mut = mutated_pop.get("X")

    changed_inds = np.any(X_mut != X_init, axis=1)
    frac_changed = float(np.mean(changed_inds))
    assert frac_changed < 0.05, f"Expected buggy fraction changed < 0.05, got {frac_changed}"


def test_sv22_sbx_crossover_difference():
    """SV-22: SBX(prob=0.9, eta=15): fraction of offspring that differ from their parents in [0.87, 0.93]."""
    L = 1000
    n_matings = 1000
    problem = DummyBoxProblem(L)

    rng = np.random.default_rng(42)
    X1 = rng.uniform(0.0, 1.0, size=(n_matings, L))
    X2 = rng.uniform(0.0, 1.0, size=(n_matings, L))
    parents = np.column_stack([np.arange(n_matings), np.arange(n_matings, 2 * n_matings)])
    pop = Population.new("X", np.vstack([X1, X2]))

    sbx = SBX(prob=0.9, eta=15.0)
    off = sbx.do(problem, pop, parents=parents)
    X_off = off.get("X")

    # In pymoo SBX, 2*n_matings offspring are produced
    off1 = X_off[:n_matings]
    off2 = X_off[n_matings:]

    diff1 = np.any(off1 != X1, axis=1) & np.any(off1 != X2, axis=1)
    diff2 = np.any(off2 != X1, axis=1) & np.any(off2 != X2, axis=1)
    frac_diff = float(np.mean(np.concatenate([diff1, diff2])))

    assert 0.87 <= frac_diff <= 0.93, f"Expected fraction in [0.87, 0.93], got {frac_diff}"


def test_sv23_offspring_within_bounds():
    """SV-23: Offspring stay inside [0, 1] always."""
    L = 100
    problem = DummyBoxProblem(L)
    rng = np.random.default_rng(42)

    X1 = rng.uniform(0.0, 1.0, size=(100, L))
    X2 = rng.uniform(0.0, 1.0, size=(100, L))
    parents = np.column_stack([np.arange(100), np.arange(100, 200)])
    pop = Population.new("X", np.vstack([X1, X2]))

    sbx = SBX(prob=0.9, eta=15.0)
    off = sbx.do(problem, pop, parents=parents)
    X_off = off.get("X")
    assert np.all((X_off >= 0.0) & (X_off <= 1.0))

    pm = PolynomialMutation(prob=1.0, prob_var=1.0 / L, eta=20.0)
    mut = pm.do(problem, off, inplace=False)
    X_mut = mut.get("X")
    assert np.all((X_mut >= 0.0) & (X_mut <= 1.0))


def test_sv24_solvers_use_exact_operator_settings(default_cfg: ExperimentConfig):
    """SV-24: Operator factory and solver construction uses exact config settings."""
    n_var = 500
    crossover, mutation, _ = make_operators(default_cfg, n_var)

    assert crossover.prob.value == default_cfg.sbx_pc
    assert crossover.eta.value == default_cfg.sbx_eta
    assert mutation.prob.value == 1.0
    assert mutation.prob_var.value == 1.0 / n_var
    assert mutation.eta.value == default_cfg.pm_eta

