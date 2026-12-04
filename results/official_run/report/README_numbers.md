# README: Mapping of Reported Numbers to Data Sources

Every numerical result reported in BenchZero paper tables, text, and figures is strictly
derived from stored execution runs and recorded in `stats/stats_summary.json` or `metrics.csv`.
No constant or paper result is typed by hand (AC-G-8, AC-G-11).

## 1. Single Source of Truth: `stats_summary.json` Keys

| Key | Description | Target in Report / Paper | Current Value |
|---|---|---|---|
| `N` | Parameter or computed result | Main text / tables | `15` |
| `alpha` | Parameter or computed result | Main text / tables | `0.0500` |
| `friedman_chi2` | Parameter or computed result | Main text / tables | `39.0938` |
| `friedman_p` | Parameter or computed result | Main text / tables | `0.0000` |
| `friedman_significant` | Parameter or computed result | Main text / tables | `True` |
| `iman_davenport_F` | Parameter or computed result | Main text / tables | `8.3044` |
| `iman_davenport_p` | Parameter or computed result | Main text / tables | `0.0000` |
| `improvement_nsga3_vs_nsga2` | Parameter or computed result | Main text / tables | `JSON object (6 keys)` |
| `k` | Parameter or computed result | Main text / tables | `8` |
| `mean_ranks` | Parameter or computed result | Main text / tables | `JSON object (8 keys)` |
| `n_imputed_cells` | Parameter or computed result | Main text / tables | `0` |
| `nemenyi_CD` | Parameter or computed result | Main text / tables | `2.7109` |
| `nemenyi_groups` | Parameter or computed result | Main text / tables | `List (2 items)` |
| `post_hoc_interpretable` | Parameter or computed result | Main text / tables | `True` |
| `sensitivity_S1_agrees` | Parameter or computed result | Main text / tables | `False` |
| `sensitivity_S2_agrees` | Parameter or computed result | Main text / tables | `False` |
| `smoke_run` | Parameter or computed result | Main text / tables | `False` |
| `supplementary_eps_plus_significant` | Parameter or computed result | Main text / tables | `True` |
| `supplementary_igd_plus_significant` | Parameter or computed result | Main text / tables | `True` |

## 2. Table and Figure Mappings

- **Table 2 (Solver Portfolio)**: Static registry metadata + model guarantee strings from `RESEARCH_SPECIFICATION.md` §5.1.
- **Table 3 (Regime Metrics)**: Aggregated across seeds and instances from `metrics_by_instance_solver.csv`.
- **Table 4 (Friedman Ranks)**: Mean ranks from `stats/mean_ranks.csv`; χ² and p from `stats/friedman.json`.
- **Figure 2 (Runtime Scaling)**: Mean wall-clock runtime vs problem size n from `metrics.csv`.
- **Figure 3 (HV vs Runtime)**: Mean relative HV vs wall-clock runtime on medium instances from `metrics_by_instance_solver.csv`.
- **Figure 4 (Front Projections)**: Stored non-dominated vectors of instance M1 from `raw/M1/<solver>__s*.npz`.
- **Figure 5 (CD Diagram)**: Mean ranks and CD groups from `stats/nemenyi.json`.