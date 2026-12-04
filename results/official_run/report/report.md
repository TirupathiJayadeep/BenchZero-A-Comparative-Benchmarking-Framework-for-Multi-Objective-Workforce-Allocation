# BenchZero Benchmark Report

**Run directory:** `C:\Users\admin\Downloads\FinalYearResearchProject\results\official_run`  
**Profile:** `official`  

## 1. Executive Summary

- Number of benchmark instances: 15
- Number of evaluated solvers: 8
- Friedman test statistic χ²: 39.09377664109128
- Friedman test p-value: 1.8755909023243119e-06
- Significant difference at α = 0.05: **True**
- Nemenyi Critical Difference CD: 2.7109000979507996
- Number of imputed cells (exact solvers on large instances): 0

## 2. Solver Mean Ranks

| Solver | Mean Rank |
|---|---|
| `nsga3` | 3.07 |
| `milp_eps` | 3.27 |
| `nsga2` | 3.27 |
| `list_balance` | 3.47 |
| `saga` | 4.67 |
| `greedy_cost` | 5.40 |
| `moead` | 6.23 |
| `cp_lex` | 6.63 |

## 3. Generated Artefacts

- Tables: `report/tables/` (CSV and Markdown)
- Figures: `report/figures/` (PNG 300 dpi and PDF)
- Numbers provenance: `report/README_numbers.md`
- LaTeX publication tables: `paper_tables/`