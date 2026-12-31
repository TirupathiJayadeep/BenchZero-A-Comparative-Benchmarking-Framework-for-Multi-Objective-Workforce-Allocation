# ParetoBench-WA

A reproducible benchmark for multi-objective workforce allocation across exact, heuristic and metaheuristic solvers. The three objectives are cost, maximum workload and duration-weighted skill gap.

## Run the study

Install Python 3.13 and the pinned dependencies with `python -m pip install -r requirements.lock`. Run the tests with `python -m pytest`.

- `python -m benchzero paretobench --out results/paretobench_serial` runs or resumes the 30-instance sequential benchmark.
- `python -m benchzero.pareto_reconstruction` runs or resumes the large-instance experiment using the generator reconstructed from Figure 4.
- `python -m benchzero.pareto_diagnosis` compares MILP formulations using the sequential baseline.

The first two commands score existing archives when the output directories are complete. Use a fresh output directory for a new sequential run.

## Results

| Study | Large-instance MILP mean hypervolume | Data |
|---|---:|---|
| Sequential baseline | 0.653 | [Tables and raw archives](results/paretobench_serial/) |
| Figure 4 reconstruction | 0.771 | [Summary](results/paretobench_figure4/summary.csv) · [Per-seed comparison](results/paretobench_figure4/paired.csv) |

The reconstruction uses ten weights per instance and a four-second MILP time limit per weight. It matches the published mean to three decimals. The original generator was unavailable, so the exact instance data remain uncertain.

See the [protocol and implementation choices](docs/paretobench.md) for the model, budgets and interpretation of results. The `benchzero` package also includes the earlier four-objective benchmark and its technical specifications.
