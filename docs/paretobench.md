# ParetoBench-WA reproduction

The study uses the supplied ParetoBench-WA manuscript, Sections 3–8. The similarity report describes the submission. The supplementary source code and raw archives referenced by the manuscript were absent from the attachments.

Install the project dependencies and run `python -m benchzero paretobench --out results/final --workers 1`. Use `--workers 4` for parallel execution. Each worker runs a single experiment at a time. Prefer one worker for wall-clock comparisons. Existing archives are reused, so use a fresh directory when changing the protocol or environment.

| Class | Workers | Tasks | Evaluations | MILP seconds per weight | NSGA-II population |
|---|---:|---:|---:|---:|---:|
| S | 10 | 30 | 10000 | 1 | 40 |
| M | 20 | 80 | 30000 | 2 | 60 |
| L | 30 | 150 | 60000 | 4 | 80 |

Each class uses seeds 1001–1010. Each seed defines one instance and one run of each solver. The workload, wage and skill model follows equations 1–7. The two normalization stages use different bounds. The solvers use analytical lower bounds and the maxima of 300 uniform assignments. The indicators use the pooled feasible nondominated front's ideal and nadir. A constant objective uses a unit denominator.

## Implementation choices

- NumPy's default generator draws skills, requirements, durations, wages, capacities and normalization samples in that order. Each requirement dimension is active independently with probability 0.5. An empty requirement gets one uniform value in its first dimension. The paper specifies sparse uniform requirements without a density.
- Each solver starts its own random stream from the instance seed. Greedy and random constructors process tasks in descending duration order. Local search takes the first improving feasible reassignment in task and worker index order.
- SA-MW uses geometric cooling over each weight's proposals and a penalty of 20 divided by mean capacity per excess hour. Its starting solutions are outside the proposal count. NSGA-II and MOEA/D include their initial populations in the evaluation count. MOEA/D uses the same variation operators as NSGA-II and batches parent selection before updating each neighbourhood.
- The four time-matched instances use L seeds 1001–1004. Each metaheuristic scales its evaluation budget by the ratio of MILP time to its own primary time, rounded to a multiple of ten. The calibration uses up to five trials and stops within 5% of the target. Up to three further adjustments use the closest observed timing if needed. If the target is missed, the closest measured duration is retained. Selection uses elapsed time alone. Actual seconds and time ratios are reported. The scalability experiment uses seeds 1001–1003, adding 40 workers and 250 tasks to S, M and L.
- Empty archives have zero HV and contribution. IGD+ is undefined for these archives. The mean uses the available values and the table gives the count. Shared reference points receive credit for each solver that found them.
- MILP status 0 means HiGHS met its stopping criterion, including the relative gap tolerance of 0.0001. Status 1 means a limit was reached. The scalability table separates status 0 from reported zero gaps and gives gaps as percentages. The primary gap file uses fractions.
- The paired analysis uses all 21 two-sided Wilcoxon comparisons with Holm correction. Cliff's delta compares every observation of one solver to every observation of the other. The paper displays ten pairs. The Nemenyi critical difference uses the studentised range quantile divided by the square root of two.

## Results

| Output | Contents |
|---|---|
| protocol.json | Class parameters, seeds, weights and package versions |
| metrics.csv | 210 solver runs, including archive size, seconds and quality indicators |
| tables3_4.csv | Class means, sample standard deviations for HV and IGD+ counts |
| milp_summary.csv | Counts meeting tolerance, reported zero gaps, mean and maximum gaps by class |
| calibration.csv | All timing attempts and the selected budgets |
| milp_weights.csv | 300 weight-level durations, statuses and gaps |
| table5.csv and scalability.csv | Summary and 12 equal-weight runs |
| friedman.json, ranks.csv and pairwise.csv | Omnibus test, mean ranks, critical difference and paired comparisons |
| table7.csv and time_matched.csv | Four-instance descriptive comparison |
| convergence.csv and hybrid.csv | Ten archive checkpoints and combined MILP-WS and MOEA/D HV |
| figure1.pdf through figure8.pdf and PNGs | Experimental plots |
| NPZ archives | Assignments, raw objective vectors, timings and metaheuristic checkpoints. MILP archives retain the incumbents for each successful weight. |

The manuscript uses the sequential run in `results/final`. The generator consumes one shared uniform fallback draw before durations. The original paper's source could not be located. The archived protocol uses the label `legacy` for this generator.

## Verification

Use Python 3.13.5 and install `requirements.lock`. Run `python -m pytest` from the repository root. The golden fingerprints cover the earlier four-objective generator and depend on the pinned numerical stack. The final protocol records the actual Python and package versions. HiGHS receives a one-thread option. For fresh timing measurements, set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1 before starting Python.

The command `python -m benchzero paretobench --out results/final --workers 1` rescans the archived assignments and rebuilds the statistics and plots. For a fresh experiment, use an empty path. The editable manuscript is generated from the final tables and figures with `python paper/build.py` using python-docx 1.2.0.

Two interruptions affected the final run. The original MOEA/D result for L1002 and fourth weight of MILP-WS for L1009 are retained in `results/final/interruptions`. The reruns use the original seeds, weights and budgets. The MOEA/D assignments were identical. The timing calibration log includes all attempted budgets, including interrupted trials. Run `python -m paper.verify` to check the locked versions, capacity constraints, weights, hypervolumes, ranks, Friedman statistic and timing selection.
