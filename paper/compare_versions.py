"""Check the MILP replay and the full rerun under the paper's numerical stack."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
from benchzero.paretobench import Instance, WEIGHTS, SOLVERS, front
from benchzero.pareto_report import score
from paper.version_study import BASELINE, input_fingerprints
from benchzero.metrics.hypervolume import hv_3d
from pymoo.indicators.hv import HV
from pymoo.indicators.igd_plus import IGDPlus

BASE = BASELINE
OUTPUT = Path("results/version_audit")


def compare():
    """Verify both variants, then export paired scores and a weight-level audit."""
    inputs = input_fingerprints()
    assert inputs == json.loads((OUTPUT / "inputs_paper.json").read_text())
    (OUTPUT / "inputs_locked.json").write_text(json.dumps(inputs, indent=2))
    rows, metrics, weights, shared = [], [], [], []
    for size in "ML":
        for seed in range(1001, 1011):
            model = Instance(size, seed)
            others = {}
            for solver in SOLVERS:
                if solver == "MILP-WS":
                    continue
                with np.load(BASE / f"{solver}_{size}_{seed}.npz") as archive:
                    x = archive["x"]
                    values, excess = model.evaluate(x)
                    assert not excess.any()
                    np.testing.assert_array_equal(values, archive["values"])
                    others[solver] = values
            milp_archives = {}
            for name, root in (("baseline", BASE), ("paper_stack", OUTPUT)):
                with np.load(root / f"milp_{size}_{seed}.npz") as archive:
                    x, values, details = (
                        archive["x"],
                        archive["values"],
                        archive["details"],
                    )
                    np.testing.assert_array_equal(archive["weights"], WEIGHTS)
                assert x.shape == (10, model.m) and details.shape == (10, 3)
                assert (
                    np.issubdtype(x.dtype, np.integer)
                    and (x >= 0).all()
                    and (x < model.n).all()
                )
                checked, excess = model.evaluate(x)
                assert not excess.any()
                np.testing.assert_array_equal(checked, values)
                archives = {**others, "MILP-WS": values[front(values)]}
                milp_archives[name] = archives["MILP-WS"]
                pool = np.vstack(list(archives.values()))
                ref = pool[front(pool)]
                lo = ref.min(0)
                span = np.ptp(ref, axis=0)
                span[span == 0] = 1
                z = (ref - lo) / span
                ref_keys = set(map(tuple, ref))
                for solver, raw in archives.items():
                    points = (raw - lo) / span
                    hv = hv_3d(points)
                    igd = np.nan
                    if len(points):
                        np.testing.assert_allclose(
                            hv, HV(ref_point=np.full(3, 1.1))(points)
                        )
                        igd = IGDPlus(z)(points)
                        distances = np.linalg.norm(
                            np.maximum(points[None] - z[:, None], 0), axis=2
                        )
                        np.testing.assert_allclose(igd, distances.min(1).mean())
                    metrics.append(
                        dict(
                            size=size,
                            seed=seed,
                            method=name,
                            solver=solver,
                            hv=hv,
                            igd_plus=igd,
                            points=len(raw),
                            ref_points=len(ref),
                            cr=len(ref_keys.intersection(map(tuple, raw))) / len(ref),
                        )
                    )
                scalar = ((values - model.low) / model.scale * WEIGHTS).sum(1)
                for index, (seconds, status, gap) in enumerate(details):
                    weights.append(
                        dict(
                            size=size,
                            seed=seed,
                            method=name,
                            weight=index,
                            seconds=seconds,
                            status=int(status),
                            gap_percent=100 * gap,
                            normalized_objective=scalar[index],
                        )
                    )
                rows.append(
                    dict(
                        **metrics[-1],
                        gap_percent=100 * details[:, 2].mean(),
                        seconds=details[:, 0].sum(),
                        met_tolerance=int((details[:, 1] == 0).sum()),
                        zero_gap=int((details[:, 2] == 0).sum()),
                        weighted_score=scalar.mean(),
                    )
                )
            # Sensitivity analysis only. Official scores use each arm's own pool.
            union = np.vstack([*others.values(), *milp_archives.values()])
            reference = union[front(union)]
            lower = reference.min(0)
            span = np.ptp(reference, axis=0)
            span[span == 0] = 1
            indicator = IGDPlus((reference - lower) / span)
            for method, values in milp_archives.items():
                points = (values - lower) / span
                shared.append(
                    dict(
                        size=size,
                        seed=seed,
                        method=method,
                        hv=hv_3d(points),
                        igd_plus=indicator(points),
                    )
                )
    frame = pd.DataFrame(rows)
    data = pd.DataFrame(metrics)
    baseline = pd.read_csv(BASE / "metrics.csv").query("size in ['M','L']")
    joined = data.query("method == 'baseline'").merge(
        baseline, on=["size", "seed", "solver"]
    )
    assert len(joined) == 140
    for metric in ["hv", "igd_plus", "cr"]:
        np.testing.assert_allclose(
            joined[metric + "_x"], joined[metric + "_y"], atol=1e-12
        )
    frame.to_csv(OUTPUT / "comparison.csv", index=False)
    data.to_csv(OUTPUT / "pooled_metrics.csv", index=False)
    pd.DataFrame(weights).to_csv(OUTPUT / "weights.csv", index=False)
    pd.DataFrame(shared).to_csv(OUTPUT / "common_reference_diagnostic.csv", index=False)
    summary = (
        frame.groupby(["size", "method"]).mean(numeric_only=True).drop(columns="seed")
    )
    summary.to_csv(OUTPUT / "summary.csv")
    paired = frame.pivot(
        index=["size", "seed"],
        columns="method",
        values=["hv", "igd_plus", "gap_percent", "weighted_score"],
    )
    changes = paired.xs("paper_stack", level=1, axis=1) - paired.xs(
        "baseline", level=1, axis=1
    )
    changes.to_csv(OUTPUT / "paired_changes.csv")
    data.groupby(["size", "method", "solver"])[
        ["hv", "igd_plus", "cr", "points"]
    ].mean().to_csv(OUTPUT / "solver_summary.csv")
    verify_full_rerun(data)
    if (OUTPUT / "locked_control").exists():
        compare_control()


def verify_full_rerun(replay):
    """Check fresh competitor outputs and score each full seven-solver block."""
    rows, changed = [], []
    for size in "ML":
        for seed in range(1001, 1011):
            block, _ = score(OUTPUT, size, seed, False, [], [])
            rows.extend(block)
            for solver in SOLVERS:
                if solver == "MILP-WS":
                    continue
                name = f"{solver}_{size}_{seed}.npz"
                with np.load(BASE / name) as old, np.load(OUTPUT / name) as new:
                    changed.append(
                        dict(
                            size=size,
                            seed=seed,
                            solver=solver,
                            assignments_equal=np.array_equal(old["x"], new["x"]),
                            objectives_equal=np.array_equal(
                                old["values"], new["values"]
                            ),
                        )
                    )
    frame = pd.DataFrame(rows)
    frame.to_csv(OUTPUT / "full_rerun_metrics.csv", index=False)
    archives = pd.DataFrame(changed)
    archives.to_csv(OUTPUT / "competitor_archive_check.csv", index=False)
    if archives.objectives_equal.all():
        joined = frame.merge(
            replay.query("method == 'paper_stack'"), on=["size", "seed", "solver"]
        )
        for metric in ("hv", "igd_plus", "cr"):
            np.testing.assert_allclose(
                joined[metric + "_x"], joined[metric + "_y"], atol=1e-12
            )


def compare_control():
    """Check a same-host replay of the first seed per class."""
    rows = []
    for size in "ML":
        model = Instance(size, 1001)
        filename = f"milp_{size}_1001.npz"
        for method, root in (
            ("locked_control", OUTPUT / "locked_control"),
            ("paper_stack", OUTPUT),
        ):
            with np.load(root / filename) as archive:
                values, violation = model.evaluate(archive["x"])
                details = archive["details"]
                np.testing.assert_array_equal(archive["weights"], WEIGHTS)
                np.testing.assert_array_equal(archive["values"], values)
                assert not violation.any() and details.shape == (10, 3)
            scalar = ((values - model.low) / model.scale * WEIGHTS).sum(1)
            rows.append(
                dict(
                    size=size,
                    seed=1001,
                    method=method,
                    seconds=details[:, 0].sum(),
                    gap_percent=100 * details[:, 2].mean(),
                    weighted_score=scalar.mean(),
                )
            )
    pd.DataFrame(rows).to_csv(OUTPUT / "locked_control.csv", index=False)


if __name__ == "__main__":
    compare()
