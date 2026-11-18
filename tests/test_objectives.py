"""Unit tests for objective functions f1–f4 and T0 golden values.

Test IDs: U-10, U-11, U-12, U-16, U-17, U-23, U-24, U-25, AC-P2-3.
See MATHEMATICAL_MODEL.md §5 and §11.
"""

import numpy as np
import pytest

from benchzero.instance.generator import generate_instance
from benchzero.instance.instance import WAPInstance
from benchzero.model.objectives import (
    f1_total_cost,
    f2_workload_imbalance,
    f3_skill_mismatch,
    f4_constraint_violation,
    evaluate,
    evaluate_batch,
)


def independent_eval(instance: WAPInstance, X: np.ndarray, lam: float = 1.0) -> list[float]:
    """Independent pure-Python re-implementation for test cross-validation (U-12)."""
    n, m, K = instance.n, instance.m, instance.K

    # f1
    cost = 0.0
    for i in range(n):
        for j in range(m):
            if X[i, j]:
                cost += instance.cost[i] * instance.duration[j]

    # f2
    loads = [0.0] * n
    for i in range(n):
        for j in range(m):
            if X[i, j]:
                loads[i] += instance.duration[j]
    mean_load = sum(loads) / n
    var = sum((L - mean_load) ** 2 for L in loads) / n
    f2 = var ** 0.5

    # f3
    shortfall = 0.0
    for j in range(m):
        for k in range(K):
            supply = sum(instance.skills[i, k] for i in range(n) if X[i, j])
            shortfall += max(0.0, instance.demand[j, k] - supply)

    # f4
    # U
    U = 0.0
    for j in range(m):
        workers = sum(1 for i in range(n) if X[i, j])
        U += max(0.0, instance.staffing[j] - workers) / instance.staffing[j]

    # V
    V = 0.0
    for i in range(n):
        V += max(0.0, loads[i] - instance.capacity[i]) / instance.capacity[i]

    f4 = U + lam * V
    return [cost, f2, shortfall, f4]


# ═══════════════════════════════════════════════════════════════════════════════
# U-10: T0 Table of MATHEMATICAL_MODEL.md §11
# ═══════════════════════════════════════════════════════════════════════════════

def test_u10_t0_table(t0_instance):
    """U-10: Mandatory T0 worked example rows 1–6."""
    inst = t0_instance

    # Row 1: X = [[1,1],[1,0],[0,0]] -> f1=140, f2=2.494438, f3=0.4, f4=0.0
    X1 = np.array([[1, 1], [1, 0], [0, 0]], dtype=int)
    F1 = evaluate(inst, X1)
    np.testing.assert_allclose(F1, [140.0, 2.494438, 0.4, 0.0], atol=1e-5)

    # Row 2: X = [[1,1],[0,0],[0,0]] -> f1=60, f2=2.828427, f3=0.9, f4=0.5
    X2 = np.array([[1, 1], [0, 0], [0, 0]], dtype=int)
    F2 = evaluate(inst, X2)
    np.testing.assert_allclose(F2, [60.0, 2.828427, 0.9, 0.5], atol=1e-5)

    # Row 3: X = [[1,1],[1,1],[1,0]] -> f1=300, f2=0.942809, f3=0.0, f4=0.0
    X3 = np.array([[1, 1], [1, 1], [1, 0]], dtype=int)
    F3 = evaluate(inst, X3)
    np.testing.assert_allclose(F3, [300.0, 0.942809, 0.0, 0.0], atol=1e-5)

    # Row 4: all zeros -> f1=0, f2=0, f3=2.4, f4=2.0
    X4 = np.zeros((3, 2), dtype=int)
    F4 = evaluate(inst, X4)
    np.testing.assert_allclose(F4, [0.0, 0.0, 2.4, 2.0], atol=1e-5)

    # Row 5: Row 1 with capacity c = (5, 6, 6) -> f4 = 0.2 (V = 1/5)
    inst_c5 = WAPInstance(
        id="T0_C5", n=3, m=2, K=2,
        cost=inst.cost.copy(),
        capacity=np.array([5.0, 6.0, 6.0]),
        skills=inst.skills.copy(),
        availability=inst.availability.copy(),
        demand=inst.demand.copy(),
        duration=inst.duration.copy(),
        staffing=inst.staffing.copy(),
    )
    F5 = evaluate(inst_c5, X1, lam=1.0)
    np.testing.assert_allclose(F5, [140.0, 2.494438, 0.4, 0.2], atol=1e-5)

    # Row 6: Same with lambda = 2 -> f4 = 0.4
    F6 = evaluate(inst_c5, X1, lam=2.0)
    np.testing.assert_allclose(F6, [140.0, 2.494438, 0.4, 0.4], atol=1e-5)


# ═══════════════════════════════════════════════════════════════════════════════
# U-11 & U-12: Vectorized Batch vs Single & Independent Re-implementation
# ═══════════════════════════════════════════════════════════════════════════════

def test_u11_evaluate_batch_matches_single(tiny_instances):
    """U-11: evaluate_batch equals row-wise evaluate on 200 random matrices."""
    rng = np.random.default_rng(42)
    for inst in tiny_instances[:5]:
        Xs = []
        for _ in range(40):
            X = (rng.random((inst.n, inst.m)) > 0.5) & inst.availability
            Xs.append(X)
        Xs = np.array(Xs)

        F_batch = evaluate_batch(inst, Xs, lam=1.0)
        assert F_batch.shape == (40, 4)

        for p in range(40):
            F_single = evaluate(inst, Xs[p], lam=1.0)
            np.testing.assert_allclose(F_batch[p], F_single, atol=1e-12)


def test_u12_independent_reimplementation_agrees(tiny_instances):
    """U-12: Independent re-implementation agrees with model.objectives on 500 matrices."""
    rng = np.random.default_rng(123)
    count = 0
    for inst in tiny_instances:
        for _ in range(25):
            X = (rng.random((inst.n, inst.m)) > 0.5) & inst.availability
            F_code = evaluate(inst, X, lam=1.5)
            F_indep = independent_eval(inst, X, lam=1.5)
            np.testing.assert_allclose(F_code, F_indep, atol=1e-9)
            count += 1
    assert count == 500


# ═══════════════════════════════════════════════════════════════════════════════
# U-16, U-17, U-23, U-24, U-25: Semantic and Property Tests
# ═══════════════════════════════════════════════════════════════════════════════

def test_u16_f2_population_std(t0_instance):
    """U-16: f2 uses ddof=0: loads (6,4,0) -> 2.494438."""
    inst = t0_instance
    X = np.array([[1, 1], [1, 0], [0, 0]], dtype=int)
    f2 = f2_workload_imbalance(inst, X)
    expected = float(np.std([6.0, 4.0, 0.0], ddof=0))
    assert abs(f2 - expected) < 1e-6
    assert abs(f2 - 2.494438) < 1e-5


def test_u17_f3_monotonicity(tiny_instances):
    """U-17: Adding a worker to a task never increases f3."""
    rng = np.random.default_rng(999)
    for inst in tiny_instances[:5]:
        for _ in range(20):
            X = ((rng.random((inst.n, inst.m)) > 0.6) & inst.availability).astype(int)
            f3_base = f3_skill_mismatch(inst, X)

            # Find an unassigned available pair
            unassigned = np.argwhere((X == 0) & inst.availability)
            if len(unassigned) == 0:
                continue
            i, j = unassigned[rng.integers(len(unassigned))]

            X_added = X.copy()
            X_added[i, j] = 1
            f3_added = f3_skill_mismatch(inst, X_added)

            assert f3_added <= f3_base + 1e-12, (
                f"Adding worker {i} to task {j} increased f3 from {f3_base} to {f3_added}"
            )


def test_u23_non_compensation():
    """U-23 (D1): Demand (1,1); supply (2,0) or (0,2) gives f3 = 1.0 (no cross-skill compensation)."""
    inst = WAPInstance(
        id="NON_COMP", n=2, m=1, K=2,
        cost=np.array([10.0, 10.0]), capacity=np.array([10.0, 10.0]),
        skills=np.array([[2.0, 0.0], [0.0, 2.0]]),
        availability=np.array([[True], [True]]),
        demand=np.array([[1.0, 1.0]]),
        duration=np.array([1.0]), staffing=np.array([1]),
    )
    # Assign only worker 0: supply (2,0) against demand (1,1) -> shortfall (0, 1) -> f3 = 1.0
    X_0 = np.array([[1], [0]], dtype=int)
    assert f3_skill_mismatch(inst, X_0) == pytest.approx(1.0)

    # Assign only worker 1: supply (0,2) against demand (1,1) -> shortfall (1, 0) -> f3 = 1.0
    X_1 = np.array([[0], [1]], dtype=int)
    assert f3_skill_mismatch(inst, X_1) == pytest.approx(1.0)


def test_u24_additive_capacities_no_surplus_credit():
    """U-24 (D1): Additive capacities semantics with demand (1,1)."""
    # 5 workers: W0=(1,0), W1=(0,1), W2=(0.6,0.6), W3=(0.6,0.6), W4=(0,0)
    inst = WAPInstance(
        id="ADD_CAP", n=5, m=1, K=2,
        cost=np.ones(5) * 10, capacity=np.ones(5) * 10,
        skills=np.array([
            [1.0, 0.0],
            [0.0, 1.0],
            [0.6, 0.6],
            [0.6, 0.6],
            [0.0, 0.0],
        ]),
        availability=np.ones((5, 1), dtype=bool),
        demand=np.array([[1.0, 1.0]]),
        duration=np.array([1.0]), staffing=np.array([1]),
    )
    # Team {W0, W1}: supply (1,1) -> f3 = 0.0
    X_01 = np.array([[1], [1], [0], [0], [0]], dtype=int)
    assert f3_skill_mismatch(inst, X_01) == pytest.approx(0.0)

    # Team {W2} alone: supply (0.6, 0.6) -> shortfall (0.4, 0.4) -> f3 = 0.8
    X_2 = np.array([[0], [0], [1], [0], [0]], dtype=int)
    assert f3_skill_mismatch(inst, X_2) == pytest.approx(0.8)

    # Team {W2, W3}: supply (1.2, 1.2) -> f3 = 0.0 (surplus earns nothing)
    X_23 = np.array([[0], [0], [1], [1], [0]], dtype=int)
    assert f3_skill_mismatch(inst, X_23) == pytest.approx(0.0)

    # Team {W2, W3, W4}: supply (1.2, 1.2) -> f3 = 0.0
    X_234 = np.array([[0], [0], [1], [1], [1]], dtype=int)
    assert f3_skill_mismatch(inst, X_234) == pytest.approx(0.0)

    # Empty team: supply (0, 0) -> shortfall (1, 1) -> f3 = 2.0
    X_empty = np.zeros((5, 1), dtype=int)
    assert f3_skill_mismatch(inst, X_empty) == pytest.approx(2.0)


def test_ac_p2_3_evaluate_batch_performance_l5():
    """AC-P2-3: evaluate_batch on 100 random matrices of instance L5 (500x40) completes quickly (< 5s)."""
    import time
    # Load L5 cfg
    cfg_l5 = {
        "id": "L5", "n": 500, "m": 40, "K": 5,
        "sigma_skill": 0.9, "sigma_demand": 0.5, "rho_avail": 0.5, "seed": 56,
    }
    inst = generate_instance(cfg_l5)
    rng = np.random.default_rng(42)
    # Generate 100 random matrices respecting availability
    Xs = (rng.random((100, 500, 40)) > 0.5) & inst.availability[np.newaxis, :, :]

    t0 = time.perf_counter()
    F = evaluate_batch(inst, Xs)
    elapsed = time.perf_counter() - t0

    assert F.shape == (100, 4)
    print(f"\nevaluate_batch(100, 500, 40) completed in {elapsed:.3f}s")
    assert elapsed < 5.0, f"evaluate_batch took {elapsed:.3f}s, threshold is 5.0s"
