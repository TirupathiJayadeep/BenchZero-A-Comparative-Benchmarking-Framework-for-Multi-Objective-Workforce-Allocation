"""Tables and plots for the ParetoBench-WA experiments."""

from itertools import combinations
import json
import platform
from importlib.metadata import version

import numpy as np
import pandas as pd
from scipy.stats import rankdata, wilcoxon

from benchzero.metrics.hypervolume import hv_3d
from benchzero.paretobench import CLASSES, Instance, SOLVERS, WEIGHTS, front, lattice
from benchzero.stats.friedman import friedman_test
from benchzero.stats.nemenyi import nemenyi_test


def score(root, size, seed, matched, convergence, gaps, *, generator="legacy"):
    """Validate assignment archives and score them against one pooled reference."""
    model = Instance(size, seed, generator=generator)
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
                    proven=int(status == 0),
                    gap_percent=100 * gap,
                    milp=exact,
                    greedy=greedy,
                    local=local,
                )
            )
    frame = pd.DataFrame(rows)
    frame.to_csv(root / "scalability.csv", index=False)
    table = frame.groupby("size", sort=False).mean().drop(columns="seed")
    table["proven"] = frame.groupby("size").proven.sum()
    table.to_csv(root / "table5.csv")
    return table


def report(root):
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
    comparison(root, summary)
    matched = pd.DataFrame(matched)
    targets = matched.loc[matched.solver == "MILP-WS"].set_index("seed").seconds
    matched["milp_seconds"] = matched.seed.map(targets)
    matched["time_ratio"] = matched.seconds / matched.milp_seconds
    matched.to_csv(root / "time_matched.csv", index=False)
    matched.groupby("solver", sort=False)[["hv", "igd_plus", "seconds"]].agg(
        ["mean", "std"]
    ).to_csv(root / "table7.csv")
    posthoc = statistics(root, frame)
    plots(root, frame, trace, scaling(root), posthoc, matched)


def comparison(root, summary):
    """Compare measured class means with Tables 3 and 4 of ParetoBench-WA."""
    published = {
        "hv": [
            [0.094, 0.023, 0.003],
            [0.435, 0.293, 0.348],
            [0.476, 0.359, 0.378],
            [0.817, 0.790, 0.771],
            [0.521, 0.448, 0.415],
            [0.575, 0.438, 0.372],
            [0.623, 0.539, 0.428],
        ],
        "igd_plus": [
            [0.623, 0.798, 0.792],
            [0.243, 0.302, 0.251],
            [0.223, 0.262, 0.246],
            [0.049, 0.063, 0.069],
            [0.182, 0.146, 0.118],
            [0.142, 0.177, 0.152],
            [0.082, 0.106, 0.148],
        ],
        "cr": [
            [0, 0, 0],
            [0.039, 0.009, 0.009],
            [0.055, 0.041, 0.034],
            [0.294, 0.217, 0.118],
            [0.089, 0.295, 0.348],
            [0.100, 0.096, 0.166],
            [0.451, 0.345, 0.324],
        ],
    }
    rows = []
    for metric, means in published.items():
        for solver, values in zip(SOLVERS, means):
            for size, reference in zip("SML", values):
                measured = summary.loc[(size, solver), metric]
                rows.append(
                    dict(
                        metric=metric,
                        solver=solver,
                        size=size,
                        paper=reference,
                        measured=measured,
                        difference=measured - reference,
                    )
                )
    pd.DataFrame(rows).to_csv(root / "comparison.csv", index=False)


def plots(root, frame, trace, scale, posthoc, matched):
    """Produce the experimental figures in paper order."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(fig, number):
        fig.tight_layout()
        fig.savefig(root / f"figure{number}.pdf")
        plt.close(fig)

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
            f"{int(row.proven)}/3",
            (size, row.seconds),
            xytext=(0, 7),
            textcoords="offset points",
        )
    axes[1].set(ylabel="Seconds", title="Equal-weight MILP")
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
