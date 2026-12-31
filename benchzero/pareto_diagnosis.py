"""Paired sensitivity analysis for the large ParetoBench-WA instances."""

from pathlib import Path

import numpy as np
import pandas as pd

from benchzero.metrics.hypervolume import hv_3d
from benchzero.paretobench import Instance, SOLVERS, WEIGHTS, exact_run, front


def _bounds(points):
    reference = points[front(points)]
    span = np.ptp(reference, axis=0)
    return reference.min(axis=0), np.where(span == 0, 1, span)


def _scores(points, bounds):
    lower, span = bounds
    return hv_3d((points - lower) / span)


def compare(baseline, variants, output):
    """Evaluate each variant against its own pooled front and the baseline bounds."""
    rows, weights, extensions = [], [], []
    for seed in range(1001, 1011):
        model = Instance("L", seed)
        others = {
            s: np.load(baseline / f"{s}_L_{seed}.npz")["values"]
            for s in SOLVERS
            if s != "MILP-WS"
        }
        baseline_bounds = None
        archives = []
        for method, root in {"baseline": baseline, **variants}.items():
            with np.load(root / f"milp_L_{seed}.npz") as data:
                x, values, details = data["x"], data["values"], data["details"]
            checked, violation = model.evaluate(x)
            archives.append(x)
            if len(x) != 10 or violation.any() or not np.array_equal(checked, values):
                raise ValueError(f"Invalid weighted assignments {method} {seed}")
            pooled = np.vstack([values, *others.values()])
            bounds = _bounds(pooled)
            if baseline_bounds is None:
                baseline_bounds = bounds
            no_moead = _bounds(
                np.vstack([values, *[v for s, v in others.items() if s != "MOEA-D"]])
            )
            normalized = (values - model.low) / model.scale
            scalar = (normalized * WEIGHTS).sum(1)
            # A feasible point from another archive can certify a missed improvement.
            feasible = (pooled - model.low) / model.scale
            best_archived = (feasible @ WEIGHTS.T).min(axis=0)
            for index, (seconds, status, gap) in enumerate(details):
                weights.append(
                    dict(
                        method=method,
                        seed=seed,
                        weight=index,
                        seconds=seconds,
                        status=int(status),
                        gap=gap,
                        normalized_value=scalar[index],
                        best_archived=best_archived[index],
                        excess_over_archived=scalar[index] - best_archived[index],
                    )
                )
            rows.append(
                dict(
                    method=method,
                    seed=seed,
                    hv=_scores(values, bounds),
                    fixed_bounds_hv=_scores(values, baseline_bounds),
                    diagnostic_without_moead=_scores(values, no_moead),
                    gap_percent=details[:, 2].mean() * 100,
                    limits=int(details[:, 1].sum()),
                    mean_scalar=scalar.mean(),
                    points=len(front(values)),
                    seconds=details[:, 0].sum(),
                    max_weight_seconds=details[:, 0].max(),
                    missed_improvements=int(np.sum(scalar > best_archived + 1e-9)),
                )
            )
        # Additional effort is reported separately from the single-pass benchmark.
        candidates = np.vstack(archives)
        objectives = model.evaluate(candidates)[0]
        best = np.argmin((objectives / model.scale) @ WEIGHTS.T, axis=0)
        for method, subset in (
            ("best_per_weight", best),
            ("all_incumbents", front(objectives)),
        ):
            selected = objectives[subset]
            bounds = _bounds(np.vstack([selected, *others.values()]))
            extensions.append(
                dict(
                    seed=seed,
                    method=method,
                    hv=_scores(selected, bounds),
                    fixed_bounds_hv=_scores(selected, baseline_bounds),
                    points=len(front(selected)),
                )
            )
            np.savez(
                output / f"{method}_L_{seed}.npz", x=candidates[subset], values=selected
            )
    pd.DataFrame(extensions).to_csv(output / "extensions.csv", index=False)
    frame = pd.DataFrame(rows)
    frame.to_csv(output / "instances.csv", index=False)
    pd.DataFrame(weights).to_csv(output / "weights.csv", index=False)
    means = frame.groupby("method", sort=False).mean().drop(columns="seed")
    means["limits"] = frame.groupby("method").limits.sum()
    means["missed_improvements"] = frame.groupby("method").missed_improvements.sum()
    means["max_weight_seconds"] = frame.groupby("method").max_weight_seconds.max()
    means["hv_difference_from_paper"] = means.hv - 0.771
    means.to_csv(output / "summary.csv")


def main():
    """Run a controlled MILP variant on the archived primary instances."""
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline", type=Path, default=Path("results/paretobench_serial")
    )
    parser.add_argument(
        "--out", type=Path, default=Path("results/paretobench_diagnosis")
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    variants = {"tightened": args.out / "tightened"}
    for method, root in variants.items():
        root.mkdir(exist_ok=True)
        for seed in range(1001, 1011):
            exact_run("L", seed, root / f"milp_L_{seed}.npz", **{method: True})
    if (args.out / "warm_start").is_dir():
        variants["warm_start"] = args.out / "warm_start"
    compare(args.baseline, variants, args.out)


if __name__ == "__main__":
    main()
