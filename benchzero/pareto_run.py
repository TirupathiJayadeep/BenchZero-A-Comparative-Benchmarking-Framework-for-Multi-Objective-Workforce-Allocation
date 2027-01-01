"""Run or resume ParetoBench-WA experiments."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchzero.paretobench import CLASSES, exact_run, approximate_run, matched_run


def jobs(root):
    """Enumerate the primary and scalability MILP jobs."""
    for size in CLASSES:
        for seed in range(1001, 1004):
            yield size, seed, root / f"scale_{size}_{seed}.npz", True
    for size in "SML":
        for seed in range(1001, 1011):
            yield size, seed, root / f"milp_{size}_{seed}.npz", False


def run(root, workers):
    """Execute independent runs and generate the study outputs."""
    root.mkdir(parents=True, exist_ok=True)
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    if workers == 1:
        for size in "SML":
            for seed in range(1001, 1011):
                approximate_run(size, seed, root)
        for job in jobs(root):
            exact_run(*job)
        for seed in range(1001, 1005):
            matched_run(seed, root)
    else:
        _parallel(root, workers)
    from benchzero.pareto_report import report

    report(root, workers=workers)


def _parallel(root, workers):
    with ProcessPoolExecutor(workers) as pool:
        futures = [
            pool.submit(approximate_run, size, seed, root)
            for size in "SML"
            for seed in range(1001, 1011)
        ]
        futures.extend(
            pool.submit(exact_run, *job) for job in jobs(root) if not job[2].exists()
        )
        for future in futures:
            future.result()
        list(pool.map(matched_run, range(1001, 1005), [root] * 4))


def main(argv=None):
    """Parse the ParetoBench-WA command line."""
    import argparse

    parser = argparse.ArgumentParser(prog="python -m benchzero paretobench")
    parser.add_argument("--out", type=Path, default=Path("results/paretobench"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)
    run(args.out, args.workers)
    return 0


if __name__ == "__main__":
    main()
