"""Reconstruct the Figure 4 generator and run paired large-instance experiments."""

from pathlib import Path
import numpy as np
import pandas as pd
from benchzero.pareto_report import score
from benchzero.paretobench import Instance, SOLVERS, WEIGHTS, solve, _save_archive


def run(root):
    """Generate all seven archives on each reconstructed instance."""
    root.mkdir(parents=True, exist_ok=True)
    for seed in range(1001, 1011):
        model = Instance("L", seed, generator="figure4")
        path = root / f"milp_L_{seed}.npz"
        if not path.exists():
            x, details = model.exact(WEIGHTS, 4)
            values, excess = model.evaluate(x)
            if len(x) != 10 or excess.any():
                raise ValueError(f"Bad MILP archive {seed}")
            _save_archive(
                path, x=x, values=values, details=np.array(details), weights=WEIGHTS
            )
    for seed in range(1001, 1011):
        model = Instance("L", seed, generator="figure4")
        for solver in SOLVERS:
            if solver == "MILP-WS":
                continue
            path = root / f"{solver}_L_{seed}.npz"
            if not path.exists():
                _save_archive(path, **solve(model, solver, model.budget))


def report(root):
    """Score each reconstructed instance against its own seven-solver front."""
    rows, gaps, convergence = [], [], []
    for seed in range(1001, 1011):
        block, _ = score(root, "L", seed, False, convergence, gaps, generator="figure4")
        rows.extend(block)
    frame = pd.DataFrame(rows)
    frame.to_csv(root / "metrics.csv", index=False)
    pd.DataFrame(gaps).to_csv(root / "milp_weights.csv", index=False)
    pd.DataFrame(convergence).to_csv(root / "convergence.csv", index=False)
    summary = frame.groupby("solver", sort=False).agg(
        hv=("hv", "mean"),
        hv_sd=("hv", "std"),
        igd_plus=("igd_plus", "mean"),
        cr=("cr", "mean"),
        points=("points", "mean"),
        seconds=("seconds", "mean"),
    )
    summary.to_csv(root / "summary.csv")
    baseline = pd.read_csv(root.parent / "paretobench_serial" / "metrics.csv")
    baseline = baseline[baseline["size"] == "L"]
    paired = frame.merge(
        baseline, on=["size", "seed", "solver"], suffixes=("_figure4", "_legacy")
    )
    paired["hv_change"] = paired.hv_figure4 - paired.hv_legacy
    paired.to_csv(root / "paired.csv", index=False)


if __name__ == "__main__":
    root = Path("results/paretobench_figure4")
    run(root)
    report(root)
