# ParetoBench-WA reproduction

The study uses the supplied ParetoBench-WA manuscript, Sections 3–8. The similarity report describes the submission. The supplementary source code and raw archives referenced by the manuscript were absent from the attachments.

Install the project dependencies and run `python -m benchzero paretobench --out results/paretobench_serial`. Use `--workers 4` for parallel execution. Each worker runs a single experiment at a time. Prefer one worker for wall-clock comparisons. Existing archives are reused, so use a fresh directory when changing the protocol or environment.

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
- The four time-matched instances use L seeds 1001–1004. Each metaheuristic scales its evaluation budget by the ratio of MILP time to its own primary time, rounded to a multiple of ten. If it misses the target by more than 20%, one correction uses the observed time and retains the closer run. Actual seconds and time ratios are reported. The scalability experiment uses seeds 1001–1003, adding 40 workers and 250 tasks to S, M and L.
- Empty archives have zero HV and contribution. IGD+ is undefined for these archives. The mean uses the available values and the table gives the count. Shared reference points receive credit for each solver that found them.
- MILP status 0 means HiGHS met its stopping criterion, including the relative gap tolerance of 0.0001. Status 1 means a limit was reached. The scalability table counts status 0 and reports gaps as percentages. The primary gap file uses fractions.
- The paired analysis uses all 21 two-sided Wilcoxon comparisons with Holm correction. Cliff's delta compares every observation of one solver to every observation of the other. The paper displays ten pairs. The Nemenyi critical difference uses 2.949.

## Results

| Output | Contents |
|---|---|
| protocol.json | Class parameters, seeds, weights and package versions |
| metrics.csv | 210 solver runs, including archive size, seconds and quality indicators |
| tables3_4.csv | Class means, sample standard deviations for HV and IGD+ counts |
| comparison.csv | Measured and published means for Tables 3 and 4, with measured minus published differences |
| milp_weights.csv | 300 weight-level durations, statuses and gaps |
| table5.csv and scalability.csv | Summary and 12 equal-weight runs |
| friedman.json, ranks.csv and pairwise.csv | Omnibus test, mean ranks, critical difference and paired comparisons |
| table7.csv and time_matched.csv | Four-instance descriptive comparison |
| convergence.csv and hybrid.csv | Ten archive checkpoints and combined MILP-WS and MOEA/D HV |
| figure3.pdf through figure8.pdf | Experimental plots |
| NPZ archives | Assignments, raw objective vectors, timings and metaheuristic checkpoints. MILP archives retain the incumbents for each successful weight. |

The local environment uses Python 3.13, NumPy 2.4.0 and SciPy 1.16.3. The manuscript reports NumPy 2.5.4 and SciPy 1.18.1. The random generator details and time-limited optimization affect numerical agreement. Compare the measured columns directly with the manuscript values.

## Large-instance MILP investigation

### Figure 4 reconstruction

Run `python -m benchzero.pareto_reconstruction` with the sequential baseline available in `results/paretobench_serial`. The reconstructed generator uses the same Beta skills, 50% mask and uniform requirements, with a fixed 0.5 first-skill fallback for empty rows. This avoids consuming an extra random draw before duration generation. The original stream remains available as `legacy`.

For medium seed 3 (1003), the reconstruction gives 377 total hours, maximum capacity 31 and a cost-heavy MILP solution at cost 12950.76, makespan 31 and skill gap 20.44. These align with the approximate leftmost plotted star. The original stream gives 379 hours and cost 12988.39 at makespan 30. Some intermediate plotted points still differ. The figure supports the changed stream position but cannot uniquely identify the mask or fallback rule.

The reconstruction runs ten weights for each of the ten large seeds, using the original SciPy backend, four-second limit per weight and relative gap tolerance of 0.0001. The six other algorithms are rerun on the same instances to construct valid reference fronts. The paired file compares seed labels across generators. The two generators produce different instances, so differences include changes to the pooled fronts. Each output directory has its own raw archives.

Run `python -m benchzero.pareto_diagnosis` after the sequential study. This compares the original MILP with a worker-major formulation that bounds the epigraph by the ceiling of the workload lower bound and the largest capacity. It also evaluates the archived warm-start experiment when available. The experimental backend is included with the diagnostic outputs for inspection. It used an independently installed HiGHS Python interface 1.15.1 and is outside the project dependencies.

The ten original HV scores agreed with an independent pymoo calculation. Omitting MOEA/D as a diagnostic left the original large-instance mean unchanged. The 100 baseline scalar problems reached the time limit 68 times. Another feasible assignment in the saved archives improved 38 of those 68 scalar objectives and four of the 32 solves that met the relative gap tolerance. The solver reports its gap on the linear objective before subtraction of normalization constants. The weight file also reports the normalized objective and its excess over the best archived feasible value.

| Experiment | Mean HV | Mean solver gap | Mean nondominated points |
|---|---:|---:|---:|
| Original | 0.6530 | 0.437% | 7.9 |
| Tightened | 0.6534 | 2.341% | 8.4 |
| Warm start | 0.5626 | 0.243% | 7.2 |

The warm start supplies the best of the local-search solution and previous weighted solutions. It improved the average normalized scalar objective from 0.2787 to 0.2721. Several weights converged to the same assignment, reducing the range of trade-offs covered. The reference bounds also change with the solver output. The fixed-bound analysis gives the same overall conclusion. Three runs with extreme elapsed times were repeated, and the original files are marked interrupted in the diagnosis folder.

The three-pass extension uses 30 solves per instance. Selecting the best assignment for each of the ten weights gave mean HV 0.6913. Keeping all nondominated incumbents gave 0.7348 with 14.5 points per instance. This closes about 69% of the difference from the paper's 0.771. The single-pass benchmark remains the comparison for Table 3. The experiment establishes the impact of time limits and archive coverage. Matching the published instances requires the original generator, including the requirement mask and random draw order.

## Single-pass archive experiments

Each experiment used ten weights, one native HiGHS 1.15.1 solve per weight, a four-second solver limit and one thread. The improving-incumbent archive scored 0.5552 versus 0.5395 for its final solutions. The feasible-solution callback archive scored 0.5886 versus 0.6088 for its final solutions. The archive scores only use events recorded by four seconds. The final solutions are taken when the solver returns. Actual return times can exceed the configured limit. The original SciPy baseline remains the recommended paper comparison. The diagnostic ZIP includes scripts, timings and the per-seed scores. Run the scripts as modules from the project root with the existing sequential results and optional native HiGHS backend.
