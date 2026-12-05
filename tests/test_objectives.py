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
    """Independent pure-Python re-implementation of paper Equations (2)-(5) (U-12)."""
    n, m, K = instance.n, instance.m, instance.K

    # f1 (Eq. 2)
    cost = 0.0
    for i in range(n):
        for j in range(m):
            if X[i, j]:
                cost += instance.cost[i] * instance.duration[j]

    # f2 (Eq. 3, population std)
    loads = [0.0] * n
    for i in range(n):
        for j in range(m):
            if X[i, j]:
                loads[i] += instance.duration[j]
    mean_load = sum(loads) / n
    var = sum((L - mean_load) ** 2 for L in loads) / n
    f2 = var ** 0.5

    # f3 (Eq. 4, per-assignment shortfall sum)
    shortfall = 0.0
    for i in range(n):
        for j in range(m):
            if X[i, j]:
                for k in range(K):
                    shortfall += max(0.0, instance.demand[j, k] - instance.skills[i, k])

    # f4 (Eq. 5, raw unnormalized penalty)
    U = 0.0
    for j in range(m):
        workers = sum(1 for i in range(n) if X[i, j])
        U += max(0.0, instance.staffing[j] - workers)

    V = 0.0
    for i in range(n):
        V += max(0.0, loads[i] - instance.capacity[i])

    f4 = U + lam * V
    return [cost, f2, shortfall, f4]


# ═══════════════════════════════════════════════════════════════════════════════
# U-10: T0 Worked Examples for Paper Equations (2)–(5)
# ═══════════════════════════════════════════════════════════════════════════════

def test_u10_t0_table(t0_instance):
    """U-10: Mandatory T0 worked example rows 1–6 under Eq. (2)-(5)."""
    inst = t0_instance

    # Row 1: X = [[1,1],[1,0],[0,0]] -> f1=140, f2=2.494438, f3=1.5, f4=0.0
    X1 = np.array([[1, 1], [1, 0], [0, 0]], dtype=int)
    F1 = evaluate(inst, X1)
    np.testing.assert_allclose(F1, [140.0, 2.494438, 1.5, 0.0], atol=1e-5)

    # Row 2: X = [[1,1],[0,0],[0,0]] -> f1=60, f2=2.828427, f3=0.9, f4=1.0
    X2 = np.array([[1, 1], [0, 0], [0, 0]], dtype=int)
    F2 = evaluate(inst, X2)
    np.testing.assert_allclose(F2, [60.0, 2.828427, 0.9, 1.0], atol=1e-5)

    # Row 3: X = [[1,1],[1,1],[1,0]] -> f1=300, f2=0.942809, f3=2.2, f4=0.0
    X3 = np.array([[1, 1], [1, 1], [1, 0]], dtype=int)
    F3 = evaluate(inst, X3)
    np.testing.assert_allclose(F3, [300.0, 0.942809, 2.2, 0.0], atol=1e-5)

    # Row 4: all zeros -> f1=0, f2=0, f3=0.0, f4=3.0
    X4 = np.zeros((3, 2), dtype=int)
    F4 = evaluate(inst, X4)
    np.testing.assert_allclose(F4, [0.0, 0.0, 0.0, 3.0], atol=1e-5)

    # Row 5: Row 1 with capacity c = (5, 6, 6) -> load[0]=6 exceeds 5 by 1 hour -> f4 = 1.0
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
    np.testing.assert_allclose(F5, [140.0, 2.494438, 1.5, 1.0], atol=1e-5)

    # Row 6: Same with lambda = 2 -> f4 = 2.0
    F6 = evaluate(inst_c5, X1, lam=2.0)
    np.testing.assert_allclose(F6, [140.0, 2.494438, 1.5, 2.0], atol=1e-5)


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


def test_u17_f3_monotonicity_linear_eq4(tiny_instances):
    """U-17 (Eq. 4): Adding a worker assignment increases or keeps f3 equal (linear non-negative M_ij >= 0)."""
    rng = np.random.default_rng(999)
    for inst in tiny_instances[:5]:
        for _ in range(20):
            X = ((rng.random((inst.n, inst.m)) > 0.6) & inst.availability).astype(int)
            f3_base = f3_skill_mismatch(inst, X)

            unassigned = np.argwhere((X == 0) & inst.availability)
            if len(unassigned) == 0:
                continue
            i, j = unassigned[rng.integers(len(unassigned))]

            X_added = X.copy()
            X_added[i, j] = 1
            f3_added = f3_skill_mismatch(inst, X_added)

            assert f3_added >= f3_base - 1e-12


def test_u23_non_compensation_per_assignment():
    """U-23 (Eq. 4): No cross-skill and no cross-worker compensation in per-assignment f3."""
    inst = WAPInstance(
        id="NON_COMP", n=2, m=1, K=2,
        cost=np.array([10.0, 10.0]), capacity=np.array([10.0, 10.0]),
        skills=np.array([[2.0, 0.0], [0.0, 2.0]]),
        availability=np.array([[True], [True]]),
        demand=np.array([[1.0, 1.0]]),
        duration=np.array([1.0]), staffing=np.array([1]),
    )
    # Assign worker 0 alone: ||max(0, (1,1)-(2,0))||_1 = 1.0
    assert f3_skill_mismatch(inst, np.array([[1], [0]], dtype=int)) == pytest.approx(1.0)
    # Assign worker 1 alone: ||max(0, (1,1)-(0,2))||_1 = 1.0
    assert f3_skill_mismatch(inst, np.array([[0], [1]], dtype=int)) == pytest.approx(1.0)
    # Assign BOTH specialists: per Eq. (4), no cross-worker compensation -> 1.0 + 1.0 = 2.0
    assert f3_skill_mismatch(inst, np.array([[1], [1]], dtype=int)) == pytest.approx(2.0)


def test_u24_per_assignment_shortfall_properties():
    """U-24 (Eq. 4): Per-assignment shortfall worked cases with demand (1,1)."""
    inst = WAPInstance(
        id="PER_ASSIGN", n=5, m=1, K=2,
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
    # Team {W0, W1}: 1.0 + 1.0 = 2.0
    assert f3_skill_mismatch(inst, np.array([[1], [1], [0], [0], [0]], dtype=int)) == pytest.approx(2.0)
    # W2 alone: (1-0.6) + (1-0.6) = 0.8
    assert f3_skill_mismatch(inst, np.array([[0], [0], [1], [0], [0]], dtype=int)) == pytest.approx(0.8)
    # Team {W2, W3}: 0.8 + 0.8 = 1.6
    assert f3_skill_mismatch(inst, np.array([[0], [0], [1], [1], [0]], dtype=int)) == pytest.approx(1.6)
    # Empty team: zero assigned -> f3 = 0.0
    assert f3_skill_mismatch(inst, np.zeros((5, 1), dtype=int)) == pytest.approx(0.0)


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
