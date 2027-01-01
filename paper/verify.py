"""Check the archived study against its locked environment and reported metrics."""

from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
from pymoo.indicators.hv import HV
from scipy.stats import friedmanchisquare, rankdata
from benchzero.paretobench import Instance, SOLVERS, WEIGHTS, front

ROOT = Path(__file__).resolve().parents[1]


def verify():
    """Independently recompute HV, ranks and the Friedman statistic."""
    root = ROOT / "results" / "final"
    protocol = json.loads((root / "protocol.json").read_text())
    assert protocol["workers"] == protocol["solver_threads"] == 1
    assert protocol["generator"] == "legacy"
    assert platform.python_version() == protocol["python"]
    for entry in (ROOT / "requirements.lock").read_text().splitlines():
        name, pin = entry.split("==")
        assert version(name) == pin, name
    metrics = pd.read_csv(root / "metrics.csv")
    assert len(metrics) == 210
    indicator = HV(ref_point=np.full(3, 1.1))
    for (size, seed), group in metrics.groupby(["size", "seed"]):
        model = Instance(size, seed)
        archives = {}
        for name in SOLVERS:
            prefix = "milp" if name == "MILP-WS" else name
            with np.load(root / f"{prefix}_{size}_{seed}.npz") as data:
                values, excess = model.evaluate(data["x"])
                assert not excess.any()
                np.testing.assert_array_equal(values, data["values"])
                if name == "MILP-WS":
                    np.testing.assert_array_equal(data["weights"], WEIGHTS)
                    assert data["details"].shape == (10, 3)
                archives[name] = values
        pooled = np.vstack(list(archives.values()))
        ref = pooled[front(pooled)]
        span = np.ptp(ref, axis=0)
        for name, values in archives.items():
            points = (values - ref.min(0)) / np.where(span == 0, 1, span)
            hv = indicator(points) if len(points) else 0.0
            expected = group.loc[group.solver == name, "hv"].item()
            np.testing.assert_allclose(hv, expected, atol=1e-12)
    values = metrics.pivot(index=["size", "seed"], columns="solver", values="hv")
    ranks = pd.read_csv(root / "ranks.csv").set_index("solver")
    np.testing.assert_allclose(
        rankdata(-values, axis=1).mean(0), ranks.loc[values.columns, "rank"]
    )
    chi = friedmanchisquare(*values.to_numpy().T).statistic
    np.testing.assert_allclose(
        chi, json.loads((root / "friedman.json").read_text())["chi2"]
    )
    attempts = pd.read_csv(root / "calibration.csv")
    for (seed, solver), group in attempts.groupby(["seed", "solver"]):
        best = (group.seconds - group.target).abs().idxmin()
        assert group.loc[best, "selected"] and group.selected.sum() == 1
    assert len(attempts.groupby(["seed", "solver"])) == 12


if __name__ == "__main__":
    verify()
