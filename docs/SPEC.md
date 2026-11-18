# BenchZero Specification (Frozen)

**Status**: LOCKED — do not modify without re-running all experiments.

## Objectives

| ID | Name | Formula | Notes |
|----|------|---------|-------|
| f1 | Total labour cost | `Σ_i Σ_j ρ_i · h_j · x_ij` | Linear |
| f2 | Workload imbalance | `std_dev({Σ_j h_j · x_ij : i ∈ W})` | Non-linear; exact solvers use MAD proxy, rescore on true f2 |
| f3 | Skill mismatch | `Σ_j Σ_k max(0, d_jk − Σ_i s_ik · x_ij)` | Per-task, per-skill shortfall |
| f4 | Constraint violation | `Σ_i max(0, Σ_j h_j·x_ij − c_i) + λ·Σ_j max(0, r_j − Σ_i x_ij)` | λ = 10; feasibility gate |

## Feasibility Policy

- Hard constraints: capacity (`Σ_j h_j·x_ij ≤ c_i`), availability (`x_ij = 0` if `j ∉ A_i`), staffing (`Σ_i x_ij ≥ r_j`).
- Exact solvers enforce all as hard constraints → f4 = 0 always.
- Metaheuristics: availability enforced via decode mask; capacity and staffing penalized via f4.
- **Indicator space**: (f1, f2, f3) on feasible solutions only (f4 = 0). Feasibility rate reported separately.

## Encoding (Metaheuristics)

- Genotype: `x ∈ [0,1]^(n·m)` (continuous random keys).
- Decoding: `X_ij = 1 if x[i*m + j] ≥ 0.5 else 0`, then zero out unavailable pairs.
- Repair: if worker i is over capacity, drop assignments by ascending priority (cheapest h_j first).
- Operators: SBX (pc=0.9, eta=15), polynomial mutation (pm=1/L, eta=20), L = n·m.

## Termination

- Metaheuristics: min(300 generations, 600s wall-clock).
- Exact solvers: 3,600s per run, shared across ε-grid points with unused time rolled forward.
- Heuristics: no time limit (deterministic, near-instant).

## ε-Grid (Exact Solvers)

- Sweep (ε2, ε3) on a 7×7 grid between payoff-table bounds.
- δ = 1e-3 (augmentation coefficient).
- f4 is dropped from the grid (hard-constrained, always 0).

## Population and Reference Directions

- NSGA-II, SA-GA: population 100.
- NSGA-III: Das-Dennis directions with p=6 for 3 indicator objectives → 28 reference points. Population = 100 (rounded up from 28).
- MOEA/D: 28 subproblems (matching reference directions), 15 neighbours, Tchebycheff decomposition.

## Seeds

- 1 instance per configuration (generator seed in JSON).
- Seeds 1–3 for stochastic solvers; deterministic solvers run once.

## Reference Front and Normalization

- Per-instance reference front: non-dominated union of all feasible solutions from all solvers and seeds.
- Normalize objectives to [0,1] using the reference front's ideal and nadir.
- HV reference point: (1.1, 1.1, 1.1). Relative HV = HV(A) / HV(reference front).

## Statistical Validation

- Rank solvers per instance by seed-averaged relative HV (rank 1 = best, ties averaged).
- Exact solvers missing on large instances get worst rank.
- Friedman test: `12N/(k(k+1)) · [ΣR² − k(k+1)²/4]`.
- Nemenyi CD: `q_α · √(k(k+1)/(6N))` with q_α from studentized range distribution.
- Assert: ranks per instance sum to k(k+1)/2 = 36 for k=8.
