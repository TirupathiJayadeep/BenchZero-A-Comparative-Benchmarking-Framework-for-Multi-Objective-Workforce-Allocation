"""ParetoBench-WA three-objective model and scalarised solvers."""

from itertools import product
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix, eye, kron, vstack, hstack

CLASSES = {
    "S": (10, 30, 10000, 1, 40),
    "M": (20, 80, 30000, 2, 60),
    "L": (30, 150, 60000, 4, 80),
    "XL": (40, 250, 0, 12, 0),
}


def lattice(step, offset=0):
    """Generate simplex weights with an optional positive offset."""
    points = np.array([p for p in product(range(step + 1), repeat=3) if sum(p) == step])
    return (points / step + offset) / (1 + 3 * offset)


WEIGHTS = lattice(3, 0.02)


class Instance:
    def __init__(self, size, seed, *, generator="legacy"):
        self.n, self.m, self.budget, self.limit, self.population = CLASSES[size]
        self.seed = seed
        rng = np.random.default_rng(seed)
        skills = rng.beta(2.5, 2, (self.n, 5))
        req = rng.random((self.m, 5)) * (rng.random((self.m, 5)) < 0.5)
        if generator not in ("legacy", "figure4"):
            raise ValueError(f"Unknown generator {generator}")
        # Keep the original stream for archived experiments. The Figure 4
        # reconstruction uses a deterministic fallback for empty rows.
        req[req.sum(1) == 0, 0] = rng.random() if generator == "legacy" else 0.5
        self.d = rng.integers(1, 9, self.m)
        wages = 20 + 30 * skills.mean(1) + rng.normal(0, 2, self.n)
        total = self.d.sum()
        self.cap = np.ceil(1.35 * total / self.n * rng.uniform(0.8, 1.2, self.n))
        if self.cap.sum() < 1.25 * total:
            self.cap = np.ceil(self.cap * 1.25 * total / self.cap.sum())
        shortfall = np.maximum(req[:, None] - skills, 0).sum(2) / req.sum(1)[:, None]
        self.cost = self.d[:, None] * wages
        self.gap = self.d[:, None] * shortfall
        self.tasks = np.arange(self.m)
        self.order = np.argsort(-self.d, kind="stable")
        self.low = np.array(
            [
                self.cost.min(1).sum(),
                max(self.d.max(), total / self.n),
                self.gap.min(1).sum(),
            ]
        )
        sample = rng.integers(self.n, size=(300, self.m))
        self.scale = self.evaluate(sample)[0].max(0) - self.low
        self.scale[self.scale == 0] = 1
        self.penalty = 20 / self.cap.mean()

    def evaluate(self, x):
        loads = np.zeros((len(x), self.n))
        np.add.at(loads, (np.arange(len(x))[:, None], x), self.d)
        values = np.column_stack(
            (
                self.cost[self.tasks, x].sum(1),
                loads.max(1),
                self.gap[self.tasks, x].sum(1),
            )
        )
        return values, np.maximum(loads - self.cap, 0).sum(1)

    def construct(self, rng, weight=None):
        loads = np.zeros(self.n)
        x = np.empty(self.m, int)
        for j in self.order:
            available = loads + self.d[j] <= self.cap
            if not available.any():
                raise ValueError("Greedy construction exhausted capacity")
            if weight is None:
                i = rng.choice(np.flatnonzero(available))
            else:
                score = (
                    self.cost[j] * weight[0]
                    + self.gap[j] * weight[2]
                    + np.maximum(loads.max(), loads + self.d[j]) * weight[1]
                )
                i = np.argmin(np.where(available, score, np.inf))
            x[j] = i
            loads[i] += self.d[j]
        return x

    def local(self, x, weight):
        x = x.copy()
        loads = np.bincount(x, self.d, minlength=self.n)
        while True:
            for j, old in enumerate(x):
                duration = self.d[j]
                peak = loads.max()
                loads[old] -= duration
                delta = (
                    (self.cost[j] - self.cost[j, old]) * weight[0]
                    + (self.gap[j] - self.gap[j, old]) * weight[2]
                    + (np.maximum(loads.max(), loads + duration) - peak) * weight[1]
                )
                moves = np.flatnonzero(
                    (loads + duration <= self.cap) & (delta < -1e-12)
                )
                if len(moves):
                    x[j] = moves[0]
                    loads[x[j]] += duration
                    break
                loads[old] += duration
            else:
                return x

    def exact(self, weights, limit, *, tightened=False):
        if tightened:
            # Worker-major columns group the variables of each capacity row.
            assignment = kron(np.ones((1, self.n)), eye(self.m))
            loads = kron(eye(self.n), self.d[None, :])
        else:
            assignment = kron(eye(self.m), np.ones((1, self.n)))
            loads = kron(self.d[None, :], eye(self.n))
        matrix = hstack(
            [
                vstack([assignment, loads, loads]),
                csr_matrix(np.r_[np.zeros(self.m + self.n), -np.ones(self.n)][:, None]),
            ]
        )
        constraints = LinearConstraint(
            matrix,
            np.r_[np.ones(self.m), np.full(2 * self.n, -np.inf)],
            np.r_[np.ones(self.m), self.cap, np.zeros(self.n)],
        )
        solutions, details = [], []
        for weight in weights:
            cost, peak, gap = weight / self.scale
            coefficients = cost * self.cost + gap * self.gap
            if tightened:
                coefficients = coefficients.T
            objective = np.r_[coefficients.ravel(), peak]
            lower = np.zeros(len(objective))
            upper = np.ones(len(objective))
            lower[-1] = np.ceil(self.low[1]) if tightened else 0
            upper[-1] = self.cap.max() if tightened else np.inf
            start = perf_counter()
            result = milp(
                objective,
                integrality=np.r_[np.ones(self.n * self.m), int(tightened)],
                bounds=Bounds(lower, upper),
                constraints=constraints,
                options={"time_limit": limit, "mip_rel_gap": 1e-4},
            )
            details.append(
                [
                    perf_counter() - start,
                    result.status,
                    getattr(result, "mip_gap", None),
                ]
            )
            if result.x is not None:
                if tightened:
                    solutions.append(result.x[:-1].reshape(self.n, self.m).argmax(0))
                else:
                    solutions.append(result.x[:-1].reshape(self.m, self.n).argmax(1))
        return np.array(solutions).reshape(-1, self.m), details


def _save_archive(path, **fields):
    temporary = path.with_suffix(".partial.npz")
    np.savez(temporary, **fields)
    temporary.replace(path)


def exact_run(size, seed, path, scaling=False, *, tightened=False):
    """Persist MILP incumbents and per-weight termination details."""
    if path.exists():
        return
    model = Instance(size, seed)
    weights = np.full((1, 3), 1 / 3) if scaling else WEIGHTS
    x, details = model.exact(
        weights,
        12 if scaling else model.limit,
        tightened=tightened,
    )
    values, violation = model.evaluate(x)
    if violation.any() or not len(x):
        raise RuntimeError(f"Invalid MILP result {size} {seed}")
    _save_archive(
        path, x=x, values=values, details=np.array(details, float), weights=weights
    )


def anneal(model, budget, rng):
    """Yield feasible accepted moves and proposal counts across the ten weights."""
    count = budget // 10
    temperatures = np.geomspace(0.08, 0.0001, count)
    for weight in WEIGHTS:
        x = model.construct(rng)
        loads = np.bincount(x, model.d, minlength=model.n)
        values = model.evaluate(x[None])[0][0]
        energy = ((values - model.low) / model.scale) @ weight
        tasks = rng.integers(model.m, size=count)
        targets = rng.integers(model.n, size=count)
        thresholds = -temperatures * np.log(rng.random(count))
        for j, new, threshold in zip(tasks, targets, thresholds):
            old = x[j]
            loads[old] -= model.d[j]
            loads[new] += model.d[j]
            trial = np.array(
                [
                    values[0] + model.cost[j, new] - model.cost[j, old],
                    loads.max(),
                    values[2] + model.gap[j, new] - model.gap[j, old],
                ]
            )
            violation = np.maximum(loads - model.cap, 0).sum()
            score = (
                (trial - model.low) / model.scale
            ) @ weight + model.penalty * violation
            accepted = score <= energy + threshold
            if accepted:
                x[j] = new
                values, energy = trial, score
            else:
                loads[new] -= model.d[j]
                loads[old] += model.d[j]
            yield x[None].copy() if accepted and not violation else None, 1


def children(model, rng, left, right):
    """Apply uniform crossover and random reassignment mutation."""
    crossover = (rng.random((len(left), 1)) < 0.9) & (rng.random(left.shape) < 0.5)
    x = np.where(crossover, right, left)
    mutate = rng.random(x.shape) < 1.5 / model.m
    x[mutate] = rng.integers(model.n, size=mutate.sum())
    return x


def select(x, values, violation, size):
    """Select survivors by constrained dominance and crowding distance."""
    from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
    from pymoo.operators.survival.rank_and_crowding.metrics import (
        calc_crowding_distance,
    )

    feasible = np.flatnonzero(violation == 0)
    ranks = np.full(len(x), len(x))
    crowd = np.zeros(len(x))
    for rank, front in enumerate(NonDominatedSorting().do(values[feasible])):
        ids = feasible[front]
        ranks[ids] = rank
        crowd[ids] = calc_crowding_distance(values[ids])
    order = np.lexsort((-crowd, ranks, violation))[:size]
    return x[order], values[order], violation[order], crowd[order], ranks[order]


def nsga(model, budget, rng):
    """Generate NSGA-II populations within the evaluation budget."""
    size = model.population
    x = np.array([model.construct(rng) for _ in range(size)])
    values, violation = model.evaluate(x)
    yield x, size
    for start in range(size, budget, size):
        x, values, violation, crowd, rank = select(x, values, violation, size)
        a, b = rng.integers(size, size=(2, 2, min(size, budget - start)))
        better = (violation[a] < violation[b]) | (
            (violation[a] == violation[b])
            & ((rank[a] < rank[b]) | ((rank[a] == rank[b]) & (crowd[a] >= crowd[b])))
        )
        parents = x[np.where(better, a, b)]
        offspring = children(model, rng, *parents)
        trial, penalties = model.evaluate(offspring)
        yield offspring, len(offspring)
        x = np.vstack((x, offspring))
        values = np.vstack((values, trial))
        violation = np.r_[violation, penalties]


def moead(model, budget, rng):
    """Generate neighbourhood offspring and update Tchebycheff subproblems."""
    weights = lattice(8)
    size = len(weights)
    neighbours = np.argsort(np.linalg.norm(weights[:, None] - weights, axis=2), axis=1)[
        :, :8
    ]
    x = np.array([model.construct(rng) for _ in weights])
    values, violation = model.evaluate(x)
    values = (values - model.low) / model.scale
    ideal = values.min(0)
    yield x.copy(), size
    for start in range(size, budget, size):
        order = rng.permutation(size)[: budget - start]
        parents = neighbours[order[:, None], rng.integers(8, size=(len(order), 2))]
        global_mating = rng.random(len(order)) >= 0.9
        parents[global_mating] = rng.integers(size, size=(global_mating.sum(), 2))
        offspring = children(model, rng, x[parents[:, 0]], x[parents[:, 1]])
        trial, penalties = model.evaluate(offspring)
        trial = (trial - model.low) / model.scale
        yield offspring, len(offspring)
        for i, group in enumerate(neighbours[order]):
            if penalties[i] == 0:
                ideal = np.minimum(ideal, trial[i])
            ids = rng.permutation(group)
            old = (weights[ids] * abs(values[ids] - ideal)).max(
                1
            ) + model.penalty * violation[ids]
            new = (weights[ids] * abs(trial[i] - ideal)).max(
                1
            ) + model.penalty * penalties[i]
            replace = ids[new < old][:2]
            x[replace] = offspring[i]
            values[replace] = trial[i]
            violation[replace] = penalties[i]


def front(values):
    """Return indices of unique nondominated objective vectors."""
    from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting

    unique, indices = np.unique(values, axis=0, return_index=True)
    if not len(unique):
        return indices
    return indices[NonDominatedSorting().do(unique, only_non_dominated_front=True)]


def solve(model, solver, budget):
    """Return the feasible archive, timing and convergence snapshots."""
    rng = np.random.default_rng(model.seed)
    start = perf_counter()
    if solver == "Random Search":
        batches = (
            (
                rng.integers(model.n, size=(min(1000, budget - i), model.m)),
                min(1000, budget - i),
            )
            for i in range(0, budget, 1000)
        )
    elif solver in ("Greedy-MW", "LS-MW"):
        greedy = [model.construct(None, w / model.scale) for w in WEIGHTS]
        if solver == "LS-MW":
            greedy = [model.local(x, w / model.scale) for x, w in zip(greedy, WEIGHTS)]
        batches = [(np.array(greedy), 10)]
    else:
        batches = {"SA-MW": anneal, "NSGA-II": nsga, "MOEA-D": moead}[solver](
            model, budget, rng
        )
    points, steps = [], []
    used = 0
    for x, count in batches:
        if x is not None:
            points.append(x)
            steps.extend(range(used + 1, used + len(x) + 1))
        used += count
    x = np.vstack(points).reshape(-1, model.m)
    values, violation = model.evaluate(x)
    valid = violation == 0
    x, values, steps = x[valid], values[valid], np.array(steps)[valid]
    snapshots = {}
    if solver in ("SA-MW", "NSGA-II", "MOEA-D"):
        for fraction in range(1, 11):
            prefix = values[steps <= budget * fraction // 10]
            snapshots[f"step{fraction}"] = prefix[front(prefix)]
    keep = front(values)
    return dict(
        x=x[keep],
        values=values[keep],
        seconds=perf_counter() - start,
        evaluations=used,
        **snapshots,
    )


SOLVERS = (
    "Random Search",
    "Greedy-MW",
    "LS-MW",
    "MILP-WS",
    "SA-MW",
    "NSGA-II",
    "MOEA-D",
)


def approximate_run(size, seed, root):
    """Run the six non-MILP solvers for one instance."""
    model = Instance(size, seed)
    for solver in SOLVERS:
        if solver == "MILP-WS":
            continue
        path = root / f"{solver}_{size}_{seed}.npz"
        if not path.exists():
            _save_archive(path, **solve(model, solver, model.budget))


def matched_run(seed, root):
    """Calibrate each large-instance budget against the measured MILP duration."""
    model = Instance("L", seed)
    target = np.load(root / f"milp_L_{seed}.npz")["details"][:, 0].sum()
    for solver in SOLVERS[-3:]:
        path = root / f"matched_{solver}_L_{seed}.npz"
        if path.exists():
            continue
        baseline = np.load(root / f"{solver}_L_{seed}.npz")
        budget = max(
            100, round(model.budget * target / float(baseline["seconds"]) / 10) * 10
        )
        result = solve(model, solver, budget)
        result = _calibrate(model, solver, result, target)
        _save_archive(path, **result)


def _calibrate(model, solver, result, target):
    """Allow one timing correction and keep the closest run."""
    if abs(result["seconds"] / target - 1) <= 0.2:
        return result
    adjusted = max(
        100, round(result["evaluations"] * target / result["seconds"] / 10) * 10
    )
    retry = solve(model, solver, adjusted)
    if abs(retry["seconds"] - target) < abs(result["seconds"] - target):
        return retry
    return result
