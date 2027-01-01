"""Repeat the medium and large study under the paper's numerical stack."""

from pathlib import Path
from hashlib import sha256
import json
from importlib.metadata import version
import os
import platform

import numpy as np
from scipy.optimize._highspy import _core

from benchzero.paretobench import Instance, approximate_run, exact_run, SOLVERS


BASELINE = Path(os.environ.get("PARETOBENCH_AUDIT_BASELINE", "results/final"))
OUTPUT = Path("results/version_audit")


def input_fingerprints():
    """Fingerprint every array used to construct the weighted MILPs."""
    fingerprints = {}
    for size in "ML":
        for seed in range(1001, 1011):
            model = Instance(size, seed)
            arrays = (model.d, model.cap, model.cost, model.gap, model.low, model.scale)
            digest = sha256()
            for array in arrays:
                digest.update(np.ascontiguousarray(array, dtype="<f8").tobytes())
            fingerprints[f"{size}-{seed}"] = digest.hexdigest()
    return fingerprints


def run(locked_control=False):
    """Run both classes and check the locked archives against the same instances."""
    pin_files = ["requirements.lock"]
    if not locked_control:
        pin_files.append("requirements-paper-stack.txt")
    pins = dict(
        entry.split("==")
        for file in pin_files
        for entry in Path(file).read_text().splitlines()
        if entry.strip()
    )
    packages = {name: version(name) for name in pins}
    if packages != pins or platform.python_version() != "3.13.5":
        raise RuntimeError("Use Python 3.13.5 and both sets of pins for this audit")
    threads = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
    if any(os.environ.get(name) != "1" for name in threads):
        raise RuntimeError(
            "Set the three numerical thread variables to 1 before starting Python"
        )
    OUTPUT.mkdir(exist_ok=True)
    metadata = dict(
        python=platform.python_version(),
        packages=packages,
        highs=".".join(
            str(getattr(_core, "HIGHS_VERSION_" + part))
            for part in ("MAJOR", "MINOR", "PATCH")
        ),
        threads=1,
        platform=platform.platform(),
        processor=platform.processor(),
        milp_seconds_per_weight={"M": 2, "L": 4},
        weights_per_instance=10,
        workflow="one sequential run per solver and instance",
    )
    if locked_control:
        control = OUTPUT / "locked_control"
        control.mkdir(exist_ok=True)
        (control / "environment.json").write_text(json.dumps(metadata, indent=2))
        for size in "ML":
            exact_run(size, 1001, control / f"milp_{size}_1001.npz")
        return
    (OUTPUT / "environment.json").write_text(json.dumps(metadata, indent=2))
    (OUTPUT / "inputs_paper.json").write_text(
        json.dumps(input_fingerprints(), indent=2)
    )
    for size in "ML":
        for seed in range(1001, 1011):
            model = Instance(size, seed)
            for solver in SOLVERS:
                prefix = "milp" if solver == "MILP-WS" else solver
                with np.load(BASELINE / f"{prefix}_{size}_{seed}.npz") as data:
                    values, excess = model.evaluate(data["x"])
                    if excess.any():
                        raise ValueError("Infeasible baseline assignment")
                    np.testing.assert_array_equal(values, data["values"])
            exact_run(size, seed, OUTPUT / f"milp_{size}_{seed}.npz")
    for size in "ML":
        for seed in range(1001, 1011):
            approximate_run(size, seed, OUTPUT)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--locked-control",
        action="store_true",
        help="Repeat the first seed of each class with the original stack.",
    )
    run(locked_control=parser.parse_args().locked_control)
