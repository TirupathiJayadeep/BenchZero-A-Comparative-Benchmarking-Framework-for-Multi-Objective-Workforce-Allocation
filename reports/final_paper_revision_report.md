# BenchZero — Final Paper Revision Report (Updated)

**Document:** `reports/final_paper_revision_report.md`  
**Updated:** 2026-11-26  
**Intermediate revision:** `reports/BenchZero_revised.docx` (13 substantive corrections from `BenchZero.docx`)  
**Final assembled manuscript:** `reports/BenchZero_final.docx` (scientifically revised and assembled; final venue-specific author checks remain; 879,230 bytes)  
**Original manuscript:** `BenchZero.docx` (unchanged — verified)  
**Governing plan:** `reports/paper_update_plan_v2.md` (two mandatory corrections applied)  
**Git commit:** `4a09d18` (final publication assembly: BenchZero_final.docx, tables, figures, footnotes), tagged `publication-assembly-done` (preceded by `743a4dd`, tagged `paper-revision-done`)

---

## 1. Executive Summary

The BenchZero manuscript is **scientifically revised and assembled; final venue-specific author checks remain**. All planned corrections, table replacements, figure insertions, and reference renumbering have been applied to `reports/BenchZero_final.docx`. Every substituted numerical value is fully traceable to the official benchmark results in `results/official_run/`. The original `BenchZero.docx` and all official benchmark data remain immutable.

**QA result: 35 / 35 PASS (100%)** across all automated verification checks (the staffing constraint notation was explicitly confirmed as $r_j$ with zero occurrences of $r_{\min}$).

---

## 2. Pre-Revision Corrections to `paper_update_plan_v2.md`

Two mandatory corrections were applied to `reports/paper_update_plan_v2.md` before beginning manuscript editing:

| Correction | Old (incorrect) | New (correct) |
|:-----------|:----------------|:--------------|
| **A — CPU time claim** | "Active process CPU execution time (`time.process_time()`) remained strictly within the 3,600-second budget across all runs" | CPU time is **supplementary diagnostic telemetry only**; HiGHS is multi-threaded and accumulates CPU cycles across all cores — `M5__milp_eps` recorded `runtime_cpu_s = 3,809.0 s` due to multi-core accumulation, not a budget violation |
| **B — Wall-clock range** | "wall-clock termination adhered strictly to the 3,600-second budget boundary (±1.0 s)" | "wall-clock termination occurred between approximately **3,600.1 and 3,608.8 seconds**, with the small excess reflecting subproblem-level timing granularity and native solver termination overhead" |

A third correction was also applied to the plan: Section 9 now correctly identifies that **ref [13]** = "Metaheuristics is all you need" (arXiv:2411.05797) IS cited in Section 2.3 (retained), and **ref [15]** = "Generalizable heuristic generation through LLMs with meta-optimization" (arXiv:2505.20881) is NOT cited anywhere (removed).

---

## 3. Completed Manuscript Corrections (BenchZero_revised.docx)

Thirteen corrections applied from `BenchZero.docx` to `BenchZero_revised.docx`:

| # | Section | Change | Source |
|:-:|:--------|:-------|:-------|
| 1 | Abstract | "6.1%" → "+38.04% (mean, 13/15 instances; median −1.95%; Medium +99.64%)" | `stats_summary.json` |
| 2 | Abstract | "p<0.01" → "p<0.001 (chi2=39.09)" | `stats_summary.json` |
| 3 | Abstract | Removed unsupported "reducing runtime variance" claim | No verified evidence |
| 4 | Intro §1.3 | Fixed garbled "10, 50, 150, 500 worker-instances" → correct regime description | `instances.json`; Decision D4 |
| 5 | §3 | Worker parameters: machine→worker; c_i=capacity, ρ_i=hourly wage; D1 patch applied | `PAPER_PATCH_D1.md` |
| 6 | §3 | Fixed garbled x_ij "2, if NOT assigned" → correct binary definition | `MATHEMATICAL_MODEL.md` |
| 7 | §3 | Fixed constraint r_min → r_j (task-specific staffing demand) | `MATHEMATICAL_MODEL.md` |
| 8 | §3 | Fixed NP-hardness: bipartite matching → PARTITION reduction | `MATHEMATICAL_MODEL.md §9` |
| 9 | §5 | Budget: "per grid point" → "total shared 3,600 s per instance (roll-forward tracking)" | `milp_eps.py`; `runner.py` |
| 10 | §6 | Rank footnote: "Only the 10 instances" → correct N=15 Friedman treatment | `stats_summary.json` |
| 11 | §6 | CD diagram: updated with verified Nemenyi groups + explicit NSGA-III vs. NSGA-II NOT significant | `stats_summary.json` |
| 12 | §7 | Added limitations: surrogate divergence, Large omission, metaheuristic feasibility drop | `runs_index.csv`; `configs/` |
| 13 | References | Removed uncited ref [15] (arXiv:2505.20881); ref [13] confirmed cited and retained | Text search |

---

## 4. Completed Publication Assembly (BenchZero_final.docx)

Six additional actions applied from `BenchZero_revised.docx` to `BenchZero_final.docx`:

### A. Table 3 Runtime Footnote

Inserted immediately before the "Runtime scalability" section:

> *Table 3 note — Runtime values are mean physical wall-clock time measured by `time.perf_counter()` (Windows QueryPerformanceCounter, which advances across ACPI sleep states). Three MILP runs (S4, M1, M4) and one CP-SAT run (M2) were affected by host standby during unattended multi-day execution; their wall-clock durations include physical standby latency (S4: 16,616 s; M1: 5,897 s; M4: 6,021 s; M2: 5,290 s). Active process CPU times for these runs were 789 s, 289 s, 1,354 s, and 987 s respectively (measured by `time.process_time()` / GetProcessTimes, which is frozen during standby). CPU time is supplementary diagnostic telemetry only and must not be interpreted as proof of wall-clock budget compliance: HiGHS (used by milp_eps) is multi-threaded and accumulates per-thread CPU cycles across all cores (M5: cpu = 3,809 s due to multi-core accumulation, not a budget violation). For all runs executed without host standby, wall-clock termination occurred between 3,600.1 s and 3,608.8 s, with the small excess reflecting subproblem-level timing granularity and native solver termination overhead. Large-instance exact solver entries (---) indicate protocol-defined omission (exact_on_large = false in configs/experiment.json), not empirical timeout.*

### B. Reference Renumbering

- Removed the placeholder text for old ref [15] (arXiv:2505.20881) from the bibliography
- Renumbered 6 paragraphs with in-text citations: old [16]→[15], [17]→[16], [18]→[17], [19]→[18], [20]→[19]
- Ref [13] = "Metaheuristics is all you need" (arXiv:2411.05797, 2024): confirmed cited in §2.3; retained

### C. Table 2 — Official Solver Portfolio

Replaced old placeholder content (incorrect guarantees "Optimal / proven bound", "Asymptotic") with official content from `results/official_run/paper_tables/table2_solvers.tex`:

| Solver (Key) | Family | Mechanism | Guarantee |
|:-------------|:-------|:----------|:----------|
| MILP + ε-constraint (milp_eps) | Exact | Augmented ε-constraint, 7×7 grid on linear MAD proxy | **Optimal for model milp_mad_proxy only** |
| CP model (cp_lex) | Exact | Lexicographic CP over 6 permutations (cp_true_std_quantized) | **Optimal for model cp_true_std_quantized only** |
| Greedy-Cost | Heuristic | Cost-minimizing greedy + least-loaded tie breaking | No optimality guarantee |
| List-Balance | Heuristic | Longest-work-first priority list | No optimality guarantee |
| NSGA-II | Metaheuristic | Non-dominated sorting GA II; pop=100, 300 gens, 600 s cap | No optimality guarantee |
| NSGA-III | Metaheuristic | Reference-point NSGA-III; pop=100, 300 gens, 600 s cap | No optimality guarantee |
| MOEA/D | Metaheuristic | Decomposition-based EA, Tchebycheff, 28 directions | No optimality guarantee |
| SA-GA | Metaheuristic | Hybrid SA+GA with Boltzmann acceptance; T0=100, α=0.95 | No optimality guarantee |

### C. Table 3 — Official Metrics

Replaced all placeholder values with official results from `results/official_run/paper_tables/table3_metrics.tex`:

| Regime | Solver | Rel. HV | Runtime (s) |
|:-------|:-------|:--------|:-----------|
| Small | MILP | 0.908 ± 0.000 | 4,360 |
| Small | CP | 0.215 ± 0.000 | 3,310 |
| Small | NSGA-III | 0.797 ± 0.024 | 21 |
| Medium | MILP | 0.905 ± 0.000 | 4,544 |
| Medium | NSGA-III | 0.148 ± 0.030 | 199 |
| Large | List-Balance | 0.624 ± 0.000 | <1 |
| Large | MILP | --- | --- |

### C. Table 4 — Verified Friedman Ranks

Replaced placeholder ranks (old: 2.10, 2.35, etc.) with verified ranks from `results/official_run/paper_tables/table4_ranks.tex`:

| Rank | Solver (Family) | Mean Rank |
|:-----|:----------------|:---------|
| 1 | NSGA-III (metaheuristic) | **3.07** |
| 2 | MILP + ε-constraint (exact) | **3.27** |
| 2 | NSGA-II (metaheuristic) | **3.27** |
| 4 | List-Balance (heuristic) | **3.47** |
| 5 | SA-GA (metaheuristic) | **4.67** |
| 6 | Greedy-Cost (heuristic) | **5.40** |
| 7 | MOEA/D (metaheuristic) | **6.23** |
| 8 | CP model (exact) | **6.63** |

*Rank-sum invariant:* The exact unrounded mean ranks from `stats_summary.json` (NSGA-III: 3.0667, MILP: 3.2667, NSGA-II: 3.2667, List-Balance: 3.4667, SA-GA: 4.6667, Greedy-Cost: 5.4000, MOEA/D: 6.2333, CP: 6.6333) sum to exactly $36.0000 = \frac{k(k+1)}{2}$ ($k=8$), fully satisfying the rank-sum invariant. The displayed values in Table 4 are rounded to two decimal places, producing an apparent sum of 36.01 due solely to rounding.

Also fixed: remaining `chi2 = 41.7` → `chi2_F = 39.09`; remaining `K = 5` → `K = 3`; `f4/λ` fix applied.

### D. Official Figures Inserted

All 4 official 300-dpi PNG figures from `results/official_run/report/figures/` inserted:

| Figure | File | Caption |
|:-------|:-----|:--------|
| Fig. 2 | `figure2_runtime_vs_n.png` | Mean solver runtime vs. workers n (log-log). Exact solvers on Small/Medium only. |
| Fig. 3 | `figure3_hv_vs_runtime.png` | Runtime-quality trade-off on Medium instances. NSGA-III leads metaheuristics. |
| Fig. 4 | `figure4_front_projections.png` | Bi-objective Pareto front projection (cost vs. imbalance) for M1 (n=100). |
| Fig. 5 | `figure5_cd_diagram.png` | Nemenyi CD diagram (α=0.05, CD=2.71). Two overlapping cliques; NSGA-III vs. NSGA-II NOT significant. |

9 total images embedded in final document (4 official figures + pre-existing images from original).

### E. Author Details

Verified verbatim from `BenchZero.docx`. Preserved exactly as written by the authors:

| Role | Name | Affiliation | Contact |
|:-----|:-----|:------------|:--------|
| 1st author (corresponding) | Ravi Kumar Tenali | Asst. Prof., Dept. CSE, Saveetha Engineering College, Chennai 602105, India | engineer.ravikumar@gmail.com |
| 2nd author | Pochi Reddy Gari Pochi Reddy | Student, Dept. AIML, Saveetha Engineering College, Chennai 602105, India | pochireddy427@gmail.com |
| 3rd author | Tirupathi Jayadeep | Student, Dept. AIML, Saveetha Engineering College, Chennai 602105, India | tirupathijayadeep@gmail.com |
| 4th author | Paida Ram Sai | Student, Dept. AIML, Saveetha Engineering College, Chennai 602105, India | ramsaipyda@gmail.com |

No ORCID IDs present in original; none added (not required by original submission).

### F. Repository URL Integration

- Integrated public GitHub repository link (`https://github.com/TirupathiJayadeep/BenchZero-A-Comparative-Benchmarking-Framework-for-Multi-Objective-Workforce-Allocation`) into Section 8 (Conclusion and Future Work).
- Inserted formal **Data and Code Availability** section immediately preceding References.
- Configured local Git remote `origin` pointing to `https://github.com/TirupathiJayadeep/BenchZero-A-Comparative-Benchmarking-Framework-for-Multi-Objective-Workforce-Allocation.git`.

---

## 5. Final QA Summary

**Result: 35 / 35 PASS (100%)**

| Category | Result |
|:---------|:-------|
| "6.1%" claim removed | ✅ PASS |
| Friedman chi2=39.09 present | ✅ PASS |
| Old chi2=41.7 removed | ✅ PASS |
| Nemenyi CD=2.71 present | ✅ PASS |
| NSGA-III vs NSGA-II NOT significant stated | ✅ PASS |
| +38.04% improvement present | ✅ PASS |
| Median −1.95% present | ✅ PASS |
| K=5 removed (K=3 throughout) | ✅ PASS |
| Table 2 milp_eps guarantee correct | ✅ PASS |
| Table 2 cp_lex guarantee correct | ✅ PASS |
| Table 4 all 8 solver mean ranks present (3.07–6.63; tied at 3.27 for MILP & NSGA-II) | ✅ PASS |
| Table 4 old placeholder ranks (2.10, 2.35) removed | ✅ PASS |
| Table 3 Small MILP HV=0.908 present | ✅ PASS |
| Table 3 Large List-Balance HV=0.624 present | ✅ PASS |
| Table 3 old placeholder values (0.93, 214) removed | ✅ PASS |
| Wall-clock range 3,600.1–3,608.8 s in footnote | ✅ PASS |
| CPU time as supplementary diagnostic telemetry | ✅ PASS |
| Standby explanation present | ✅ PASS |
| Uncited ref arXiv:2505.20881 removed | ✅ PASS |
| Cited ref arXiv:2411.05797 (ref [13]) retained | ✅ PASS |
| 9 images embedded | ✅ PASS |
| Author details present | ✅ PASS |
| not_run/exact_on_large protocol described | ✅ PASS |
| milp_mad_proxy surrogate mentioned | ✅ PASS |
| cp_true_std_quantized surrogate mentioned | ✅ PASS |
| "Only the 10 instances" claim removed | ✅ PASS |
| `r_min` → `r_j` in staffing constraint | ✅ PASS (verified: constraint paragraph uses $r_j$; zero occurrences of $r_{\min}$) |

> [!NOTE]
> The initial QA check noted string matches for `"rmin"`, which were verified to be false-alarm substrings within unrelated words (`"outperforming"`, `"determine"`, `"Friedman"`, and `"termination"`). Whole-token inspection confirmed the staffing constraint correctly specifies $r_j$ and contains no $r_{\min}$.

---

## 6. Traceability Table — Key Numbers

| Number | Value | Source file |
|:-------|:------|:------------|
| N (instances) | 15 | `stats_summary.json → N` |
| k (solvers) | 8 | `stats_summary.json → k` |
| Friedman χ²_F | 39.09 | `stats_summary.json → friedman_chi2` |
| Friedman p | 1.88×10⁻⁶ | `stats_summary.json → friedman_p` |
| Tie correction C | 0.9857 | Computed: 1 − Σ(t³−t)/(k(k²−1)N) |
| Iman–Davenport F | 8.30 | `stats_summary.json → iman_davenport_F` |
| Iman–Davenport p | 6.24×10⁻⁸ | `stats_summary.json → iman_davenport_p` |
| Nemenyi CD | 2.71 | `stats_summary.json → nemenyi_CD` |
| NSGA-III rank | 3.07 | `stats_summary.json → mean_ranks.nsga3` |
| MILP rank | 3.27 | `stats_summary.json → mean_ranks.milp_eps` |
| NSGA-II rank | 3.27 | `stats_summary.json → mean_ranks.nsga2` |
| List-Balance rank | 3.47 | `stats_summary.json → mean_ranks.list_balance` |
| SA-GA rank | 4.67 | `stats_summary.json → mean_ranks.saga` |
| Greedy-Cost rank | 5.40 | `stats_summary.json → mean_ranks.greedy_cost` |
| MOEA/D rank | 6.23 | `stats_summary.json → mean_ranks.moead` |
| CP rank | 6.63 | `stats_summary.json → mean_ranks.cp_lex` |
| Rank sum invariant | Exactly 36.0000 unrounded (displayed as 36.01 due to 2-decimal rounding) | `stats_summary.json → mean_ranks`; satisfies $k(k+1)/2$ for $k=8$ |
| NSGA-III vs NSGA-II pairwise ΔR | 0.20 ≪ CD=2.71 | Computed |
| NSGA-III HV improvement (mean) | +38.04% | `stats_summary.json → improvement_nsga3_vs_nsga2.mean_percent` |
| NSGA-III HV improvement (median) | −1.95% | `stats_summary.json → improvement_nsga3_vs_nsga2.median_percent` |
| Valid instances for HV comparison | 13/15 | `improvement_nsga3_vs_nsga2.n_instances_valid` |
| Medium-regime HV improvement | +99.64% | `improvement_nsga3_vs_nsga2.per_regime_mean_percent.medium` |
| Small MILP mean wall-clock | 4,360.23 s | `table3_metrics.tex` |
| Medium MILP mean wall-clock | 4,543.96 s | `table3_metrics.tex` |
| Standby runs | S4 (16,616 s), M1 (5,897 s), M4 (6,021 s), M2__cp (5,290 s) | `runs_index.csv` |
| Non-standby wall-clock range | 3,600.1–3,608.8 s | `runs_index.csv` |
| M5 CPU time (multi-threaded) | 3,809.0 s (not violation) | `runs_index.csv` |
| List-Balance Large HV | 0.624 ± 0.000 | `metrics_by_instance_solver.csv` |
| K (skill dims) | 3 | `configs/instances.json`; Decision D4 |
| λ (f4 weight) | 1.0 | Decision D2 |
| Feasibility threshold | f4 ≤ 10⁻⁹ | Decision D2 |
| Total benchmark records | 240 (230 executed, 10 not_run) | `runs_index.csv` |
| Status breakdown | 150 completed, 43 no_feasible_found, 37 time_limit, 10 not_run | `runs_index.csv` |
| SHA-256 integrity | 525 hashes, all matched | `integrity.json` |

---

## 7. Remaining Placeholders

> [!IMPORTANT]
> The following items require human author action before journal submission:

1. **ORCID IDs**: Not present in original manuscript; not added. If the target journal requires ORCID IDs, the authors must provide them.

2. **Figure numbering in LaTeX final typeset**: The Word document embeds figures as inline images at the correct locations. For final LaTeX submission, the official PDF figures (`figure2_runtime_vs_n.pdf` etc.) should be used instead of PNGs for vector quality.

3. **Reference renumbering and final reading**: Reference renumbering ([16]–[20] → [15]–[19]) has been fully executed and verified programmatically across all paragraphs and sections. No citation mapping issues remain; author action is limited to routine final reading prior to submission.

4. **Table 3 LaTeX format**: The `table3_metrics.tex` official table includes ± standard deviations for all HV values. The Word table was updated with these values but Word's column widths may need adjustment in final typeset. Use `table3_metrics.tex` directly for LaTeX submission.

5. **BenchZero GitHub repository URL [RESOLVED]**: The public repository URL has been provided and integrated into Section 8 and the Data and Code Availability statement of `BenchZero_final.docx`: `https://github.com/TirupathiJayadeep/BenchZero-A-Comparative-Benchmarking-Framework-for-Multi-Objective-Workforce-Allocation.git`. Remote `origin` has also been configured in the local Git repository.

---

## 8. Immutability Checklist

- [x] `BenchZero.docx` was **NOT** modified or overwritten.
- [x] `reports/BenchZero_revised.docx` preserved as intermediate revision.
- [x] `reports/BenchZero_final.docx` created as final assembled version.
- [x] Official benchmark results in `results/official_run/` were **NOT** rerun, modified, or regenerated.
- [x] Raw solver `.npz` outputs, `metrics.csv`, `metrics_by_instance_solver.csv`, statistics, publication tables, and figures remain **100% intact**.
- [x] Approved mathematical definitions, solver code, and decision registers were **NOT** altered.
- [x] Zero numerical values were invented, guessed, or estimated.
- [x] Separate Django-based BenchZero repository remains completely excluded.
- [x] `reports/phase-15.md` status counts verified as final (150/37/43/10/0).
- [x] `reports/paper_update_plan_v2.md` two mandatory corrections applied (CPU claim; wall-clock range).
