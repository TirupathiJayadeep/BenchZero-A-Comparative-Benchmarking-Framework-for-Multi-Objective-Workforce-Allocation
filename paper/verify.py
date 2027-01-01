"""Check the archived study against its locked environment and reported metrics."""

from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
from pymoo.indicators.hv import HV
from pymoo.indicators.igd_plus import IGDPlus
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
    pins = dict(
        entry.split("==")
        for entry in (ROOT / "requirements.lock").read_text().splitlines()
    )
    if protocol["packages"]["scipy"] == "1.18.1":
        pins.update(
            entry.split("==")
            for entry in (ROOT / "requirements-paper-stack.txt")
            .read_text()
            .splitlines()
        )
    for name, pin in pins.items():
        assert version(name) == pin, name
    for name, measured in protocol["packages"].items():
        assert version(name) == measured, name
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
        denominator = np.where(span == 0, 1, span)
        lower = ref.min(0)
        distance = IGDPlus((ref - lower) / denominator)
        ref_keys = set(map(tuple, ref))
        for name, values in archives.items():
            points = (values - lower) / denominator
            hv = indicator(points) if len(points) else 0.0
            row = group.loc[group.solver == name].iloc[0]
            np.testing.assert_allclose(hv, row.hv, atol=1e-12)
            np.testing.assert_allclose(
                distance(points) if len(points) else np.nan, row.igd_plus, atol=1e-12
            )
            cr = len(ref_keys.intersection(map(tuple, values))) / len(ref_keys)
            np.testing.assert_allclose(cr, row.cr, atol=1e-12)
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
