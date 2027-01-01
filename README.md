# ParetoBench-WA

A reproducible benchmark for multi-objective workforce allocation across exact, heuristic and metaheuristic solvers. The three objectives are cost, maximum workload and duration-weighted skill gap.

## Reproduction

Use Python 3.13.5. Install the base pins with `python -m pip install -r requirements.lock`, then apply the published study's NumPy and SciPy pins with `python -m pip install --no-deps -r requirements-paper-stack.txt`. Run `python -m pytest` to check the implementation and the instance fingerprints.

Run `python -m paper.verify` to independently check the archived results. Run `python -m benchzero paretobench --out results/final --workers 1` to validate the archived assignments and regenerate the tables and plots. For a new run, use an empty output folder. Use a single worker and set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1 before launching Python.

## Final study

- [Revised manuscript](paper/ParetoBench-WA.docx) and [PDF](paper/ParetoBench-WA.pdf)
- [Protocol and assumptions](docs/paretobench.md)
- [Results for all 210 primary runs](results/final/metrics.csv)
- [MILP gaps and stopping criteria](results/final/milp_summary.csv)
- [Time calibration trials](results/final/calibration.csv)
- [Paired tests](results/final/pairwise.csv)

The manuscript uses the final single-worker study with NumPy 2.5.4 and SciPy 1.18.1. The original supplementary generator was unavailable. The paper specifies the implemented generator and records the environment used for the final study.
