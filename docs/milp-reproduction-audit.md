# Medium and large MILP reproduction audit

The source study and the archived final run use the same stated objective and budget structure. The audit uses the 20 archived medium and large instance seeds, the same mathematical formulation, ten positive simplex weights per instance, a 2 s or 4 s solver limit per weight, one thread, and a relative gap tolerance of 0.0001. The numerical stack is the intervention. The original archived results and manuscript remain the baseline.

## Main comparison

| Measure | Paper M | Locked M | Paper-stack M | Paper L | Locked L | Paper-stack L |
|---|---:|---:|---:|---:|---:|---:|
| MILP mean HV | 0.790 | 0.724 | 0.821 | 0.771 | 0.619 | 0.796 |
| MILP mean IGD+ | 0.063 | 0.103 | 0.057 | 0.069 | 0.117 | 0.058 |
| MOEA/D mean IGD+ | 0.106 | 0.092 | 0.122 | 0.148 | 0.048 | 0.099 |
| Mean native MILP gap (%) | <0.06 | 0.588 | 0.039 | <0.06 | 0.550 | 0.025 |
| MILP weights meeting tolerance per instance | 7.9* | 4.6 | 8.1 | 8.2* | 2.6 | 8.1 |
| MILP weights reporting zero gap per instance | — | 2.3 | 2.8 | — | 0.8 | 1.5 |
| MILP seconds per instance | — | 16.59 | 8.50 | 18.5 | 38.82 | 19.41 |

*The original manuscript calls these counts proven optimal. Its raw records are unavailable. The audit reports HiGHS status 0, which includes stopping at a nonzero gap within tolerance, and gives the separate count of reported zero gaps.

The mean HV absolute error fell by about 53% on M and 83% on L. MILP HV increased on 19 of 20 instances. The average of the ten normalized scalar objectives improved on every instance. HiGHS returned fewer time limits and roughly halved mean elapsed time. The solver time limit remains a stopping option. Return time includes overhead and can exceed the option value.

All 120 rerun competitor archives had identical assignments and objective vectors to the locked archives. The full seven-solver rerun therefore reproduces the replay's HV, IGD+ and contribution ratios. MILP led all 20 medium and large blocks in the new stack.

The same-host locked control on seed 1001 took 9.47 s (M) and 28.75 s (L). The paper stack took 3.99 s and 15.91 s on those seeds. Native mean gaps moved from 0.0101% to 0.0029% on M and from 0.1353% to 0.0299% on L. The current host was faster than the archived baseline on those seeds even under the same lock. The paper-stack gains survived the contemporary control. This control covers one seed per class.

Using one common reference as a diagnostic, mean MILP HV rose from 0.716 to 0.827 on M and from 0.613 to 0.795 on L. IGD+ fell from 0.097 to 0.056 on M and from 0.138 to 0.059 on L. The improvement persists with fixed reference points and bounds. The main table follows the paper's per-arm pooled reference protocol.

## What explains the discrepancy

- **Numerical stack and time limits.** Python remains at 3.13.5. Upgrading from NumPy 2.4.0 and SciPy 1.16.3 to the reported NumPy 2.5.4 and SciPy 1.18.1 changes bundled HiGHS from 1.8.0 to 1.12.0. Fingerprints of durations, capacities, cost and skill coefficients, and search normalization bounds match across stacks for all 20 instances. Retaining the same MILP model and search budgets yielded better weighted incumbents and lower native gaps. The measurements establish a stack effect. They do not attribute the gain to a particular HiGHS heuristic or presolve change. [NumPy release](https://pypi.org/project/numpy/2.5.4/) · [SciPy release](https://pypi.org/project/scipy/1.18.1/)
- **Relative gap convention.** HiGHS measures its gap against the unshifted linear objective passed through SciPy. Subtracting the analytical normalization constant leaves the assignment argmin unchanged and changes the relative-gap denominator. The comparison uses the native solver field in both arms. Without the original raw records, the paper's exact gap convention cannot be verified.
- **Pooled reference.** The six competing archives are held fixed in the MILP replay. Each arm has its own nondominated union and ideal/nadir, as in the methodology. Better MILP points reduce the mean pooled front size from 73.8 to 44.2 on M and 164.2 to 64.6 on L. MOEA/D can consequently have higher IGD+ even when its archive is unchanged. The independent HV and IGD+ implementations agree with the benchmark calculations. A separate common-reference diagnostic holds the normalization and reference points fixed across both arms.
- **Remaining differences.** The paper leaves the exact requirement mask, empty-row fallback and RNG sequence unspecified. The original instance and solver archives are unavailable. The controlled comparison establishes identical inputs across the two local stacks. It cannot establish exact identity with the original paper's instances or identify how much of the residual disagreement is caused by the generator, solver implementation, or timing. Remaining differences include MOEA/D's large HV of about 0.499 compared with 0.428 in the paper. No generator, algorithm, pool rule or metric was tuned to the published values.

## Reproduce

The audit's locked baseline is the final study from commit `d55f667`, before the full study moved to the paper's versions. Export that commit's `results/final` to a separate directory and set `PARETOBENCH_AUDIT_BASELINE` to the exported results directory before using these commands.

Use a separate Python 3.13.5 environment. Install `requirements.lock`, then apply `requirements-paper-stack.txt` with `pip install --no-deps -r requirements-paper-stack.txt`. Set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1 before starting Python.

1. Run `python -m paper.version_study` inside the paper-stack environment. This runs the 200 MILP weights and all six competing solvers on each instance. Use an empty `results/version_audit` output location for a fresh experiment. Existing valid archives are resumed.
2. Optionally run `python -m paper.version_study --locked-control` under the original lock. This repeats seed 1001 in each class on the same host.
3. Run `python -m paper.compare_versions` with the original `requirements.lock`. This verifies the inputs, objectives, constraints, weights and archived baseline scores. It exports a weight-level audit, results for both solver pools, the same-host control and the common-reference diagnostic.

The controlled replay and the full seven-solver rerun are supplementary M/L experiments. They do not replace the archived 30-instance final study or its timing experiment.
