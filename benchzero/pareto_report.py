"""Tables and plots for the ParetoBench-WA experiments."""

from itertools import combinations
import json
import platform
from importlib.metadata import version

import numpy as np
import pandas as pd
from scipy.optimize._highspy import _core as highs_core
from scipy.stats import rankdata, wilcoxon

from benchzero.metrics.hypervolume import hv_3d
from benchzero.paretobench import CLASSES, Instance, SOLVERS, WEIGHTS, front, lattice
from benchzero.stats.friedman import friedman_test
from benchzero.stats.nemenyi import nemenyi_test


def score(root, size, seed, matched, convergence, gaps):
    """Validate assignment archives and score them against one pooled reference."""
    model = Instance(size, seed)
    archives = {}
    for name in SOLVERS:
        if matched and name == "Random Search":
            continue
        prefix = "milp" if name == "MILP-WS" else name
        if matched and name in SOLVERS[-3:]:
            prefix = "matched_" + name
        data = np.load(root / f"{prefix}_{size}_{seed}.npz")
        x = data["x"]
        values, violation = model.evaluate(x)
        if (
            (x < 0).any()
            or (x >= model.n).any()
            or violation.any()
            or not np.array_equal(values, data["values"])
        ):
            raise ValueError(f"Invalid archive {prefix} {size} {seed}")
        if name == "MILP-WS":
            details = data["details"]
            seconds = details[:, 0].sum()
            evaluations = len(details)
            values = values[front(values)]
            if not matched:
                for index, (time, status, gap) in enumerate(details):
                    gaps.append(
                        dict(
                            size=size,
                            seed=seed,
                            weight=index,
                            seconds=time,
                            status=status,
                            gap=gap,
                        )
                    )
        else:
            seconds = float(data["seconds"])
            evaluations = int(data["evaluations"])
            if (
                name in ("Random Search", *SOLVERS[-3:])
                and not matched
                and evaluations != model.budget
            ):
                raise ValueError("Incorrect evaluation count")
            if len(front(values)) != len(values):
                raise ValueError(
                    f"Dominated or repeated point in {prefix} {size} {seed}"
                )
        archives[name] = (values, seconds, evaluations, data)

    pooled = np.vstack([item[0] for item in archives.values()])
    reference = pooled[front(pooled)]
    lower = reference.min(0)
    span = np.ptp(reference, axis=0)
    span[span == 0] = 1
    normalized = (reference - lower) / span
    keys = set(map(tuple, reference))
    rows = []
    for name, (values, seconds, evaluations, data) in archives.items():
        points = (values - lower) / span
        igd = np.nan
        if len(points):
            distances = np.linalg.norm(
                np.maximum(points[None] - normalized[:, None], 0), axis=2
            )
            igd = distances.min(1).mean()
        rows.append(
            dict(
                size=size,
                seed=seed,
                solver=name,
                hv=hv_3d(points),
                igd_plus=igd,
                cr=len(keys.intersection(map(tuple, values))) / len(keys),
                seconds=seconds,
                evaluations=evaluations,
                points=len(points),
            )
        )
        if not matched and name in SOLVERS[-3:]:
            for step in range(1, 11):
                convergence.append(
                    dict(
                        size=size,
                        seed=seed,
                        solver=name,
                        step=step,
                        hv=hv_3d((data[f"step{step}"] - lower) / span),
                    )
                )
    hybrid = np.vstack([archives[name][0] for name in ("MILP-WS", "MOEA-D")])
    return rows, hv_3d((hybrid - lower) / span)


def statistics(root, frame):
    """Compute paired tests on all 30 complete instance blocks."""
    hv = frame.pivot(index=["size", "seed"], columns="solver", values="hv")[
        list(SOLVERS)
    ]
    ranks = rankdata(-hv, axis=1)
    result = friedman_test(ranks, hv.to_numpy(), metric="hv")
    posthoc = nemenyi_test(
        ranks, list(SOLVERS), friedman_significant=result["significant"]
    )
    result["critical_difference"] = posthoc["CD"]
    (root / "nemenyi.json").write_text(json.dumps(posthoc, indent=2))
    (root / "friedman.json").write_text(json.dumps(result, indent=2, default=float))
    pd.DataFrame(dict(solver=SOLVERS, rank=ranks.mean(0))).sort_values("rank").to_csv(
        root / "ranks.csv", index=False
    )
    pairs = []
    for a, b in combinations(SOLVERS, 2):
        x, y = hv[a].to_numpy(), hv[b].to_numpy()
        p = wilcoxon(x, y).pvalue if np.any(x != y) else 1.0
        delta = np.sign(x[:, None] - y).mean()
        pairs.append(dict(first=a, second=b, p=p, cliff_delta=delta))
    tests = pd.DataFrame(pairs).sort_values("p")
    tests["holm_p"] = np.minimum(
        1, np.maximum.accumulate(tests.p.to_numpy() * np.arange(len(tests), 0, -1))
    )
    tests.to_csv(root / "pairwise.csv", index=False)
    return posthoc


def scaling(root):
    """Compare equal-weight MILP and heuristic scalar values."""
    rows = []
    for size in CLASSES:
        for seed in range(1001, 1004):
            model = Instance(size, seed)
            data = np.load(root / f"scale_{size}_{seed}.npz")
            time, status, gap = data["details"][0]
            greedy = model.construct(None, 1 / model.scale)
            local = model.local(greedy, 1 / model.scale)
            values = model.evaluate(np.vstack([data["x"], greedy, local]))[0]
            exact, greedy, local = ((values - model.low) / model.scale).mean(1)
            rows.append(
                dict(
                    size=size,
                    seed=seed,
                    seconds=time,
                    tolerance_met=int(status == 0),
                    zero_gap=int(status == 0 and gap == 0),
                    gap_percent=100 * gap,
                    milp=exact,
                    greedy=greedy,
                    local=local,
                )
            )
    frame = pd.DataFrame(rows)
    frame.to_csv(root / "scalability.csv", index=False)
    table = frame.groupby("size", sort=False).mean().drop(columns="seed")
    for name in ("tolerance_met", "zero_gap"):
        table[name] = frame.groupby("size")[name].sum()
    table.to_csv(root / "table5.csv")
    return table


def report(root, *, workers=1):
    """Export the main, hybrid, scalability and time-matched results."""
    protocol = {
        "python": platform.python_version(),
        "packages": {
            name: version(name)
            for name in ("numpy", "scipy", "pymoo", "pandas", "matplotlib")
        },
        "class_fields": [
            "workers",
            "tasks",
            "evaluations",
            "seconds_per_weight",
            "nsga_population",
        ],
        "classes": CLASSES,
        "seeds": list(range(1001, 1011)),
        "scalability_seeds": [1001, 1002, 1003],
        "matched_seeds": [1001, 1002, 1003, 1004],
        "skills": 5,
        "generator": "legacy",
        "workers": workers,
        "solver_threads": 1,
        "highs": ".".join(
            str(getattr(highs_core, f"HIGHS_VERSION_{part}"))
            for part in ("MAJOR", "MINOR", "PATCH")
        ),
        "matched_tolerance": 0.05,
        "machine": platform.platform(),
        "cpu": platform.processor(),
        "requirement_probability": 0.5,
        "weights": WEIGHTS.tolist(),
        "moead_weights": lattice(8).tolist(),
        "solvers": SOLVERS,
        "hv_reference": [1.1, 1.1, 1.1],
    }
    (root / "protocol.json").write_text(json.dumps(protocol, indent=2))
    rows, convergence, gaps, hybrids, matched = [], [], [], [], []
    for size in "SML":
        for seed in range(1001, 1011):
            block, hybrid = score(root, size, seed, False, convergence, gaps)
            rows.extend(block)
            hybrids.append(
                dict(size=size, seed=seed, hv=hybrid, hv_milp=block[3]["hv"])
            )
            if size == "L" and seed <= 1004:
                matched.extend(score(root, size, seed, True, convergence, gaps)[0])
    frame = pd.DataFrame(rows)
    frame.to_csv(root / "metrics.csv", index=False)
    pd.DataFrame(gaps).to_csv(root / "milp_weights.csv", index=False)
    pd.DataFrame(hybrids).to_csv(root / "hybrid.csv", index=False)
    trace = pd.DataFrame(convergence)
    trace.to_csv(root / "convergence.csv", index=False)
    grouped = frame.groupby(["size", "solver"], sort=False)
    summary = grouped.agg(
        hv=("hv", "mean"),
        hv_sd=("hv", "std"),
        igd_plus=("igd_plus", "mean"),
        igd_count=("igd_plus", "count"),
        cr=("cr", "mean"),
        seconds=("seconds", "mean"),
        points=("points", "mean"),
    )
    summary.to_csv(root / "tables3_4.csv")
    weights = pd.DataFrame(gaps)
    weights["met_tolerance"] = weights.status == 0
    weights["zero_gap"] = weights.met_tolerance & (weights.gap == 0)
    weights["gap_percent"] = weights.gap * 100
    weights.groupby("size", sort=False).agg(
        weights=("weight", "size"),
        met_tolerance=("met_tolerance", "sum"),
        zero_gap=("zero_gap", "sum"),
        mean_gap_percent=("gap_percent", "mean"),
        max_gap_percent=("gap_percent", "max"),
        seconds=("seconds", "sum"),
    ).to_csv(root / "milp_summary.csv")
    matched = pd.DataFrame(matched)
    targets = matched.loc[matched.solver == "MILP-WS"].set_index("seed").seconds
    matched["milp_seconds"] = matched.seed.map(targets)
    matched["time_ratio"] = matched.seconds / matched.milp_seconds
    matched.to_csv(root / "time_matched.csv", index=False)
    attempts = []
    for seed in range(1001, 1005):
        for solver in SOLVERS[-3:]:
            with np.load(root / f"matched_{solver}_L_{seed}.npz") as data:
                if "calibration" in data:
                    for trial, (budget, elapsed) in enumerate(data["calibration"], 1):
                        attempts.append(
                            dict(
                                seed=seed,
                                solver=solver,
                                trial=trial,
                                evaluations=int(budget),
                                seconds=elapsed,
                                target=targets[seed],
                                selected=elapsed == float(data["seconds"]),
                            )
                        )
    if attempts:
        pd.DataFrame(attempts).to_csv(root / "calibration.csv", index=False)
    matched.groupby("solver", sort=False)[["hv", "igd_plus", "seconds"]].agg(
        ["mean", "std"]
    ).to_csv(root / "table7.csv")
    posthoc = statistics(root, frame)
    plots(root, frame, trace, scaling(root), posthoc, matched)


def plots(root, frame, trace, scale, posthoc, matched):
    """Produce the experimental figures in paper order."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(fig, number):
        fig.tight_layout()
        fig.savefig(root / f"figure{number}.pdf")
        fig.savefig(root / f"figure{number}.png", dpi=200)
        plt.close(fig)

    for number, labels in (
        (
            1,
            [
                "Instance generator",
                "Model and evaluator",
                "Solver adapters",
                "Quality indicators",
                "Statistical analysis",
                "Run archives",
            ],
        ),
        (
            2,
            [
                "Generate instance",
                "Run seven solvers",
                "Pool feasible fronts",
                "Normalise objectives",
                "Score each solver",
                "Compare ranks",
            ],
        ),
    ):
        fig, ax = plt.subplots(figsize=(10, 2.4))
        ax.axis("off")
        for index, label in enumerate(labels):
            x, y = (index % 3 if index < 3 else 5 - index), int(index < 3)
            ax.text(
                x,
                y,
                label,
                ha="center",
                va="center",
                fontsize=12,
                bbox=dict(boxstyle="round,pad=.55", fc="#edf4f9", ec="#325775"),
            )
            if index in (0, 1, 3, 4):
                direction = 1 if index < 3 else -1
                ax.annotate(
                    "",
                    (x + 0.63 * direction, y),
                    (x + 0.37 * direction, y),
                    arrowprops=dict(arrowstyle="->", color="#325775"),
                )
            if index == 2:
                ax.annotate(
                    "",
                    (x, 0.22),
                    (x, 0.78),
                    arrowprops=dict(arrowstyle="->", color="#325775"),
                )
        ax.set(xlim=(-0.6, 2.6), ylim=(-0.4, 1.4))
        save(fig, number)
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for size, ax in zip("SML", axes):
        block = frame[frame["size"] == size]
        ax.boxplot([block[block.solver == s].hv for s in SOLVERS])
        ax.set_xticks(range(1, 8), SOLVERS, rotation=45, ha="right")
        ax.set(title=size, ylabel="Hypervolume")
    save(fig, 3)

    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    names = ["Cost", "Makespan", "Skill gap"]
    for solver in SOLVERS:
        prefix = "milp" if solver == "MILP-WS" else solver
        values = np.load(root / f"{prefix}_M_1003.npz")["values"]
        values = values[front(values)]
        for ax, (i, j) in zip(axes, combinations(range(3), 2)):
            ax.scatter(
                values[:, i],
                values[:, j],
                marker="*" if prefix == "milp" else ".",
                label=solver,
                alpha=0.8,
            )
            ax.set(xlabel=names[i], ylabel=names[j])
    axes[-1].legend()
    save(fig, 4)

    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for size, ax in zip("SML", axes):
        for solver, group in trace[trace["size"] == size].groupby("solver"):
            stats = group.groupby("step").hv.agg(["mean", "std"])
            x = stats.index.to_numpy() * 10
            ax.plot(x, stats["mean"], label=solver)
            ax.fill_between(
                x,
                stats["mean"] - stats["std"],
                stats["mean"] + stats["std"],
                alpha=0.15,
            )
        ax.axhline(
            frame[(frame["size"] == size) & (frame.solver == "MILP-WS")].hv.mean(),
            linestyle="--",
            color="black",
            label="MILP-WS",
        )
        ax.set(title=size, xlabel="Budget consumed (%)", ylabel="Hypervolume")
    axes[-1].legend()
    save(fig, 5)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    frame.groupby(["solver", "size"]).seconds.mean().unstack().plot.bar(
        ax=axes[0], logy=True
    )
    axes[0].set_ylabel("Seconds")
    axes[1].plot(scale.index, scale.seconds, "o-")
    for size, row in scale.iterrows():
        axes[1].annotate(
            f"{int(row.tolerance_met)}/3",
            (size, row.seconds),
            xytext=(0, 7),
            textcoords="offset points",
        )
    axes[1].set(ylabel="Seconds", title="Equal-weight MILP (tolerance met)")
    save(fig, 6)

    fig, ax = plt.subplots(figsize=(9, 4))
    ranks = posthoc["mean_ranks"]
    cd = posthoc["CD"]
    ax.set(
        title=f"Nemenyi critical difference = {cd:.2f}",
        xlim=(-0.6, 8.6),
        ylim=(-4.8, 1.5),
    )
    ax.axis("off")
    ax.plot([1, 7], [0, 0], color="black")
    for tick in range(1, 8):
        ax.text(tick, 0.15, str(tick), ha="center")
    ax.plot([1, 1 + cd], [1, 1], "k|-")
    for index, group in enumerate(posthoc["groups"]):
        ends = [ranks[group[0]], ranks[group[-1]]]
        ax.plot(ends, [-0.3 - index * 0.18] * 2, color="black", lw=3)
    for index, solver in enumerate(sorted(ranks, key=ranks.get)):
        rank = ranks[solver]
        left = index < 4
        y = -1.6 - (index if left else 6 - index) * 0.85
        edge = 0.6 if left else 7.4
        ax.plot([rank, rank, edge], [0, y, y], color="gray", lw=0.8)
        ax.text(
            edge,
            y,
            f"{solver}  {rank:.2f}",
            ha="right" if left else "left",
            va="center",
        )
    save(fig, 7)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for ax, metric in zip(axes, ["hv", "igd_plus"]):
        matched.groupby("solver")[metric].mean().plot.bar(
            ax=ax, yerr=matched.groupby("solver")[metric].std()
        )
        ax.set_ylabel(metric)
    save(fig, 8)
