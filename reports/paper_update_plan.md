# BenchZero: Research Paper Update Plan (`BenchZero.docx`)

**Target Document:** `BenchZero.docx`  
**Governing Documents:** Canonical Blueprint v1.2, `docs/DECISION_REGISTER.md`, `docs/MATHEMATICAL_MODEL.md`, `docs/RESEARCH_SPECIFICATION.md`, `docs/audit/PAPER_TRACEABILITY.md`, and Verified Benchmark Results in `results/official_run/`  
**Data Integrity Rule:** Every reported number must derive strictly from `results/official_run/stats/stats_summary.json` or `results/official_run/metrics.csv` via `report/README_numbers.md`. No hand-typed or fabricated numbers.

---

## 1. Executive Summary & Research Integrity Core Principles

This plan provides a section-by-section specification for updating the original research manuscript `BenchZero.docx` to align with the approved canonical architecture, mathematical model, and verified official benchmark results ($N = 15$ instances, $k = 8$ solvers, 240 records, 0 errors).

### Research Integrity Mandates
1. **Statistical Significance vs. Pairwise Differences:**  
   The manuscript must clearly distinguish between the **overall omnibus test** (Friedman test across 8 solvers is statistically significant: $\chi_F^2 = 39.0938, p = 1.88 \times 10^{-6}$) and **individual pairwise comparisons**. Specifically, under the post-hoc Nemenyi test ($\text{CD} = 2.7109$), NSGA-III (rank 3.07) and NSGA-II (rank 3.27) have an absolute rank difference of $0.2000 \ll 2.7109$, meaning **there is no statistically significant difference between NSGA-III and NSGA-II**. The paper must never claim NSGA-III is statistically significantly superior to NSGA-II.
2. **NSGA-III vs. NSGA-II Relative Hypervolume Improvement:**  
   The arithmetic mean improvement across the 13 valid instances is **+38.04%**, whereas the median is **-1.95%**. This positive skew is driven by the Medium scale regime (+99.64%), where reference-point decomposition found feasible Pareto trade-offs on instances ($M_4, M_5$) where NSGA-II struggled. The calculation methodology, the exclusion of instances where $HV_{\text{NSGA-II}} = 0$, and the contrast between mean and median must be explicitly stated.
3. **Exact Solver Guarantees:**  
   Exact solvers (`milp_eps` and `cp_lex`) must be qualified as optimal *only for their specific internal proxy/quantized models* (`milp_mad_proxy` and `cp_true_std_quantized`), not for the non-linear true multi-objective problem. Large instances ($L_1$–$L_5$) were intentionally not run (`not_run`) due to exponential time limits per Approved Decision D8.

---

## 2. Section-by-Section Manuscript Update Plan

### Section 0: Title, Authors, and Front Matter

* **Current Content:**  
  Title: *"BenchZero: A Comparative Benchmarking Framework for Multi-Objective Workforce Allocation Across Exact, Heuristic, and Metaheuristic Solvers"*. Author list includes Ravi Kumar Tenali, Pochi Reddy Gari Pochi Reddy, Tirupathi Jayadeep, Paida Ram Sai.
* **What Needs to Be Updated:**  
  Verify author order, email addresses, affiliations, and formatting.
* **Approved Implementation / Verified Content:**  
  Retain original title and author affiliations.
* **Relevant Source File:** `BenchZero.docx`, paragraphs 0–5.
* **Claims to Remove/Revise:** None.
* **Author Decisions / Review Required:** Author to confirm final author list and corresponding author designations.

---

### Section 0.1: Abstract & Keywords

* **Current Content:**  
  - Claims 15 instances with "10–500 workers, 3–40 shifts/tasks".
  - Claims exact $\varepsilon$-constraint solvers suffer from exponential runtimes on large instances.
  - Claims "NSGA-III is the best in runtime–quality trade-off on medium-to-large instances, outperforming NSGA-II in hypervolume by 6.1% on average, and reducing runtime variance".
  - Claims "Friedman–Nemenyi analysis results show that there are statistically significant differences in the ranking of the solver families ($p < 0.01$)".
* **What Needs to Be Updated:**  
  1. Replace the obsolete "+6.1% average hypervolume" claim with the verified experimental findings.
  2. Clarify that while the overall Friedman test is significant ($p = 1.88 \times 10^{-6}$), top solvers (NSGA-III, MILP, NSGA-II, List-Balance) fall into a shared statistical equivalence clique under Nemenyi post-hoc testing.
  3. Update exact Friedman statistic ($\chi_F^2 = 39.09, p < 0.001$).
  4. State that exact solvers were benchmarked under a hard 3,600 s budget and safely skipped on Large instances ($L_1$–$L_5$) due to theoretical and empirical intractability (Decision D8).
* **Approved Implementation / Verified Result:**  
  - Friedman statistic: $\chi_F^2 = 39.0938$, $p = 1.88 \times 10^{-6}$.
  - NSGA-III achieves rank 1 overall (mean rank 3.07), tied with MILP (3.27) and NSGA-II (3.27).
  - Hypervolume improvement: Mean $+38.04\%$ across valid instances (driven by $+99.64\%$ on medium-scale instances), with median $-1.95\%$.
* **Relevant Source Files:**  
  - `results/official_run/stats/stats_summary.json`
  - `docs/DECISION_REGISTER.md` (Decision D8, D19)
  - `reports/phase-15.md`
* **Claims to Remove/Revise/Qualify:**  
  - *REMOVE:* "outperforming NSGA-II in hypervolume by 6.1% on average".
  - *REVISE:* Replace with exact verified metrics: NSGA-III achieves the highest overall mean rank (3.07) and exhibits substantial advantages on medium-scale instances (+99.64% relative HV gain over NSGA-II), though the pairwise difference between NSGA-III and NSGA-II across all 15 instances is not statistically significant under Nemenyi post-hoc analysis.
* **Author Review Required:** Author to approve revised abstract text.

---

### Section 1: Introduction and Contributions

* **Current Content:**  
  - Outlines the 4 contributions of the paper:
    1. Formal multi-objective workforce model with 4 conflicting objectives.
    2. Layered extensible architecture (BenchZero).
    3. Benchmarking dataset of 15 instances. Paragraph 15 garbled: mentions "10, 50, 150, 500 worker-instances" (contradicting the setup section).
    4. Empirical Pareto and scalability curves.
* **What Needs to Be Updated:**  
  1. Fix the garbled sentence in Contribution 3: The actual benchmark comprises 15 instances partitioned into Small ($n \in \{10, 20, 50\}$), Medium ($n \in \{100, 150, 200\}$), and Large ($n \in \{300, 400, 500\}$) with $m \in [3, 40]$ tasks.
  2. Clarify the role of the 4th objective ($f_4$ constraint violation): In the mathematical formulation, $f_4$ is defined as a dimensionless feasibility indicator ($f_4 \le 10^{-9}$ for feasible solutions) used both as a penalty guide during metaheuristic search and as an audit metric across all solvers (Approved Decision D2).
  3. Ensure formal alignment of contributions with the validated framework.
* **Approved Implementation / Verified Result:**  
  - Instance sizes: Small ($S_1$–$S_5$, $n=10..50$), Medium ($M_1$–$M_5$, $n=100..200$), Large ($L_1$–$L_5$, $n=300..500$).
  - Evaluated on 8 solvers across 3 families under identical evaluation rules.
* **Relevant Source Files:**  
  - `docs/BENCHMARK_DESIGN.md` §3–4
  - `docs/audit/PAPER_TRACEABILITY.md` (Item 6)
  - `docs/DECISION_REGISTER.md` (Decision D2)
* **Claims to Remove/Revise/Qualify:**  
  - *REMOVE:* Garbled text in paragraph 15 regarding "10, 50, 150, 500 worker-instances".
  - *REVISE:* Replace with canonical 15-instance specification from `instances.json`.
* **Author Review Required:** Confirm text for revised contribution bullet 3.

---

### Section 2: Related Work

* **Current Content:**  
  - Section 2.1: Multi-objective workforce and shift scheduling.
  - Section 2.2: Metaheuristic and matheuristic scheduling.
  - Section 2.3: Benchmarking methodology for optimization algorithms.
  - Section 2.4: Positioning of BenchZero and Table 1 (comparison with prior literature).
* **What Needs to Be Updated:**  
  1. Fix formatting and table layout of Table 1 (positioning of BenchZero relative to prior literature).
  2. Verify all cited works in Section 2 match valid citations in the reference list (resolve citation defects noted in `RESEARCH_SPECIFICATION.md` §8).
* **Approved Implementation / Verified Result:**  
  - Table 1 cleanly rendered comparing workforce domain coverage, cross-family comparison, common Pareto indicators, and non-parametric statistical testing.
* **Relevant Source Files:**  
  - `docs/RESEARCH_SPECIFICATION.md` §2, §8
  - `docs/audit/PAPER_TRACEABILITY.md` §A
* **Claims to Remove/Revise/Qualify:**  
  - Ensure all comparative claims against existing frameworks (e.g., lack of multi-objective workforce benchmarks combining exact, heuristic, and metaheuristic solvers) remain strictly factual.
* **Author Review Required:** Author to verify literature citations in Section 2.

---

### Section 3: Mathematical Formulation (Problem Formulation)

* **Current Content:**  
  - Contains leftover "machine" terminology (paragraphs 54–57).
  - Symbol $c_i$ is used ambiguously for both worker hourly cost and worker capacity.
  - Eq. (1) decision variable definition is garbled: *"2, if worker $i$ is NOT assigned to task $j$"*.
  - Eq. (4) skill mismatch: defines $s_i$ without units or capacity meaning.
  - Eq. (5) constraint violation: absolute unnormalized units.
  - Constraint block: contains typo $r_{\min}$ instead of task-specific demand $r_j$.
  - NP-hardness proof: attempts reduction to Generalized Assignment Problem with $h_j = 1$ (which is bipartite $b$-matching and solvable in polynomial time).
  - Asserts "exponentially many Pareto points" without citation.
* **What Needs to Be Updated:**  
  1. **Terminology & Notation:** Remove all "machine" references; replace $c_i$ for cost with hourly wage rate $\rho_i$, and use $c_i$ exclusively for maximum worker capacity (hours).
  2. **Eq. (1) Decision Variables:** Replace garbled definition with standard binary assignment:
     $$x_{ij} \in \{0, 1\}, \quad \forall i \in \mathcal{W}, j \in \mathcal{T}$$
  3. **Eq. (2) Cost ($f_1$):**
     $$f_1(X) = \sum_{i \in \mathcal{W}} \sum_{j \in \mathcal{T}} \rho_i h_j x_{ij}$$
  4. **Eq. (3) Workload Imbalance ($f_2$):** Correctly define as the true population standard deviation ($\text{ddof} = 0$) of worker workloads:
     $$f_2(X) = \sqrt{\frac{1}{n} \sum_{i \in \mathcal{W}} \left( L_i - \bar{L} \right)^2}, \quad L_i = \sum_{j \in \mathcal{T}} h_j x_{ij}, \quad \bar{L} = \frac{1}{n} \sum_{i \in \mathcal{W}} L_i$$
  5. **Eq. (4) Skill Shortfall ($f_3$):** Replace with the approved team skill-capacity shortfall formula per **Approved Decision D1 (with changes)**:
     $$f_3(X) = \sum_{j \in \mathcal{T}} \sum_{k=1}^K \max\left(0, \; d_{jk} - \sum_{i \in \mathcal{W}} s_{ik} x_{ij}\right)$$
     Incorporate the approved clarification: $s_{ik}$ is an **additive capacity contribution** in the same units as task demand $d_{jk}$ (not an individual proficiency percentage), where surplus capacity cannot compensate across tasks or skills.
  6. **Eq. (5) Constraint Violation ($f_4$):** Replace with dimensionless formulation per **Approved Decision D2**:
     $$f_4(X) = \frac{\sum_{j \in \mathcal{T}} \max\left(0, \; r_j - \sum_{i \in \mathcal{W}} x_{ij}\right)}{\sum_{j \in \mathcal{T}} r_j} + \lambda \frac{\sum_{i \in \mathcal{W}} \max\left(0, \; L_i - c_i\right)}{\sum_{i \in \mathcal{W}} c_i}$$
     with $\lambda = 1.0$, and availability strictly enforced ($x_{ij} = 0$ if $A_{ij} = 0$). Feasibility threshold: $f_4(X) \le 10^{-9}$.
  7. **Constraints:** Replace $r_{\min}$ with $r_j$ (task-specific minimum staffing demand).
  8. **NP-Hardness Proof:** Replace flawed reduction with formal reduction from **PARTITION** (or **3-PARTITION**) as documented in `MATHEMATICAL_MODEL.md` §9.
  9. **Pareto Dominance:** Define Pareto dominance over the 4 objectives ($f_1, f_2, f_3, f_4$), noting that for final Pareto sets, $f_4 \equiv 0$.
* **Relevant Source Files:**  
  - `docs/MATHEMATICAL_MODEL.md` §1–9
  - `docs/audit/PAPER_PATCH_D1.md`
  - `docs/DECISION_REGISTER.md` (Decisions D1, D2, D3, D15)
* **Claims to Remove/Revise/Qualify:**  
  - *REMOVE:* "machine" wording.
  - *REMOVE:* Flawed bipartite $b$-matching reduction sketch.
  - *REMOVE:* Unreferenced "exponentially many Pareto points" assertion.
  - *REVISE:* Full text of Section 3 using `PAPER_PATCH_D1.md` and `MATHEMATICAL_MODEL.md`.
* **Author Review Required:** Author must inspect and formally approve the mathematical text changes for Section 3.

---

### Section 4: Proposed Framework and Solver Portfolio

* **Current Content:**  
  - Figure 1 architecture diagram (contains typo "MLP" and an illustrative circular arrow).
  - Table 2: Solver Portfolio listing 8 solvers. Table claims "Optimal / proven bound" for MILP+$\varepsilon$-constraint and CP model without qualifications.
  - Brief solver descriptions: AUGMECON, CP lexicographic, Greedy-Cost, List-Balance, NSGA-II, NSGA-III, MOEA/D, SA-GA.
  - Algorithm 1 pseudocode (input line is garbled).
* **What Needs to Be Updated:**  
  1. **Figure 1:** Correct "MLP" typo to "MILP" in the architecture diagram.
  2. **Table 2:** Replace Table 2 with the verified publication LaTeX table [`table2_solvers.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table2_solvers.tex).
     - Qualify guarantees strictly:
       * `milp_eps`: *optimal for model milp_mad_proxy only* (Branch-and-bound with augmented $\varepsilon$-constraint on linear Mean Absolute Deviation proxy).
       * `cp_lex`: *optimal for model cp_true_std_quantized only* (Constraint programming with lexicographic objective ordering over 6 permutations on quantized true std).
       * Heuristics & Metaheuristics: *no optimality guarantee*.
  3. **Algorithm 1:** Clean up pseudocode inputs, initialization, reference front union, metric computation, and non-parametric statistical testing steps.
  4. **Solver Details:** Document the exact parameterizations approved in the blueprint:
     - `milp_eps`: 7-point grid per objective ($7 \times 7 = 49$ subproblems), payoff table scaling, relative gap $10^{-4}$, 3,600 s budget.
     - `cp_lex`: 6 permutations, 3 stages each, scaling factors (100 for time/cost, 10 for skills), 3,600 s budget.
     - `nsga2` & `nsga3`: Population 100, 300 generations ($30,000$ evaluations), SBX $p_c=0.9, \eta_c=20$, PM $p_m=1/L, \eta_m=20$, 600 s wall-clock cap.
     - `moead`: 28 reference directions (Das-Dennis partitions $p=2$ for $M=4$), Tchebycheff decomposition, neighborhood size $T=5$, 600 s cap.
     - `saga`: Hybrid simulated annealing with genetic operators, geometric cooling $\alpha=0.95$, $T_0=100.0$.
* **Relevant Source Files:**  
  - `results/official_run/paper_tables/table2_solvers.tex`
  - `benchzero/solvers/registry.py`
  - `docs/ALGORITHM_DESIGN.md` §1–7
  - `docs/RESEARCH_SPECIFICATION.md` §5.1
* **Claims to Remove/Revise/Qualify:**  
  - *QUALIFY:* Unqualified "Optimal/proven bound" claims in Table 2 must state the specific proxy/quantized model name.
* **Author Review Required:** Confirm that the exact mechanism descriptions match the author's paper presentation preferences.

---

### Section 5: Experimental Setup

* **Current Content:**  
  - Benchmark instances: States 15 instances ($S_1$–$S_5$, $M_1$–$M_5$, $L_1$–$L_5$). Incorrectly asserts $K=5$ skill dimensions.
  - Experimental protocol: Contradictory budget statements ("3,600 s per $\varepsilon$-constraint grid point" vs "full 3,600 s budget").
  - Hardware specifications.
  - Evaluation metrics: Relative Hypervolume ($HV_{rel}$), $\text{IGD}^+$, Additive $\varepsilon^+$, Spread $\Delta$, Feasibility %, Runtime.
  - Statistical analysis: Mentions Friedman test Eq. (13) without tie correction; mentions Nemenyi CD Eq. (14).
* **What Needs to Be Updated:**  
  1. **Instance Parameters:** Correct $K$ to **$K=3$ skill dimensions** per Approved Decision D4 and `instances.json`. State worker counts ($n \in [10, 500]$) and task counts ($m \in [3, 40]$).
  2. **Budget Protocol:** Clarify that exact solvers receive a **total shared budget of 3,600 s** per instance (not per grid point) per Approved Decision D5. Metaheuristics receive a **600 s wall-clock cap** (or $30,000$ evaluations).
  3. **Exact on Large Decision:** State explicitly that exact solvers were skipped on Large instances ($L_1$–$L_5$) and assigned `not_run` status with worst-rank imputation per Approved Decision D8, because branch-and-bound and CP models do not scale to $n \ge 300$.
  4. **Stochastic Seeds:** State that all metaheuristics were run across 3 independent seeds (`s1`, `s2`, `s3`) and metrics were aggregated by mean across seeds per instance (Approved Decision D6).
  5. **Metrics Formulation:**
     - Reference front $\mathcal{R}(I)$: Empirical non-dominated front formed from the union of all feasible solutions found by all solvers.
     - Normalized objective space $[0, 1]^4$ using ideal and nadir bounds of $\mathcal{R}(I)$. Reference point $z_{ref} = (1.1, 1.1, 1.1, 1.1)$.
     - Hypervolume: Relative Hypervolume $HV_{rel} = HV(A) / HV(\mathcal{R}) \in [0, 1]$.
     - $\text{IGD}^+$, $\varepsilon^+$, and Spread $\Delta$ formulas as defined in `docs/PARETO_METRICS.md`.
  6. **Statistical Testing Formulas:**
     - Correct Friedman equation to include tie correction:
       $$\chi_F^2 = \frac{\frac{12 N}{k(k+1)} \left[\sum_{j=1}^k R_j^2 - \frac{k(k+1)^2}{4}\right]}{1 - \frac{\sum (t^3 - t)}{N k (k^2 - 1)}}$$
     - Add Iman–Davenport $F$-statistic equation:
       $$F_F = \frac{(N-1) \chi_F^2}{N(k-1) - \chi_F^2} \sim F(k-1, \; (k-1)(N-1))$$
     - Nemenyi Critical Difference equation: $\text{CD} = q_\alpha \sqrt{\frac{k(k+1)}{6N}}$.
* **Relevant Source Files:**  
  - `docs/BENCHMARK_DESIGN.md` §1–9
  - `docs/PARETO_METRICS.md` §1–8
  - `docs/STATISTICAL_ANALYSIS.md` §1–6
  - `docs/DECISION_REGISTER.md` (Decisions D4, D5, D6, D7, D8, D14, D15)
* **Claims to Remove/Revise/Qualify:**  
  - *CORRECT:* $K=5 \rightarrow K=3$.
  - *CORRECT:* "3,600 s per grid point" $\rightarrow$ "3,600 s total shared budget per instance".
  - *ADD:* Explanation of tie correction and Iman–Davenport $F$ test.
* **Author Review Required:** Confirm setup descriptions.

---

### Section 6: Results and Discussion

* **Current Content:**  
  - Table 3: Contains preliminary/placeholder numbers (e.g. Small MILP HV 0.93; CP 0.91; NSGA-II 0.86; NSGA-III 0.88).
  - Table 4: Contains preliminary/placeholder mean ranks summing to 34.4 (MILP 2.10, NSGA-III 2.35, MOEA/D 2.95, CP 3.05, NSGA-II 4.10, SA-GA 5.20, List-Balance 7.05, Greedy-Cost 7.60).
  - Figure 2: Runtime scaling vs $n$ (placeholder graph).
  - Figure 3: Quality vs runtime trade-off (placeholder graph).
  - Figure 4: Pareto front projections for $M_1$ (placeholder graph).
  - Figure 5: CD diagram showing obsolete CD value ($2.02$).
  - Text assertions of preliminary numbers throughout Section 6.
* **What Needs to Be Updated:**  
  1. **Replace Table 3 with [`table3_metrics.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table3_metrics.tex):**
     * Exact values across Small, Medium, Large regimes for all 8 solvers:
       - **Small:** MILP $0.908 \pm 0.000$; NSGA-II $0.803 \pm 0.010$; NSGA-III $0.797 \pm 0.024$; SA-GA $0.684 \pm 0.023$; MOEA/D $0.524 \pm 0.060$; CP $0.215 \pm 0.000$; List-Balance $0.138 \pm 0.000$; Greedy-Cost $0.030 \pm 0.000$.
       - **Medium:** MILP $0.905 \pm 0.000$; List-Balance $0.221 \pm 0.000$; NSGA-III $0.148 \pm 0.030$; NSGA-II $0.122 \pm 0.041$; CP $0.058 \pm 0.000$; SA-GA $0.046 \pm 0.006$; Greedy-Cost $0.052 \pm 0.000$; MOEA/D $0.007 \pm 0.005$.
       - **Large:** List-Balance $0.624 \pm 0.000$; Greedy-Cost $0.221 \pm 0.000$; NSGA-III $0.134 \pm 0.068$; NSGA-II $0.125 \pm 0.058$; SA-GA $0.059 \pm 0.019$; MOEA/D $0.000 \pm 0.000$; Exact solvers: `---` (`not_run`).
  2. **Replace Table 4 with [`table4_ranks.tex`](file:///C:/Users/admin/Downloads/FinalYearResearchProject/results/official_run/paper_tables/table4_ranks.tex):**
     * Friedman mean ranks (lower is better):
       1. **NSGA-III:** **3.07**
       2. **MILP + $\varepsilon$-constraint:** **3.27**
       3. **NSGA-II:** **3.27**
       4. **List-Balance:** **3.47**
       5. **SA-GA:** **4.67**
       6. **Greedy-Cost:** **5.40**
       7. **MOEA/D:** **6.23**
       8. **CP model:** **6.63**
     * Verified invariants: $\sum R_j = 36.0000 = k(k+1)/2$.
     * Test statistics: $\chi_F^2 = 39.0938$ ($p = 1.88 \times 10^{-6}$), $F_F = 8.3044$ ($p = 6.24 \times 10^{-8}$).
  3. **Replace Figures 2–5 with Verified Artifacts:**
     * Figure 2: `fig2_runtime_scaling.pdf` (log-log runtime scaling showing $O(n)$ heuristic, $O(n^2)$ metaheuristic, and superlinear exact solver growth).
     * Figure 3: `fig3_hv_vs_runtime.pdf` (relative hypervolume vs wall-clock runtime on Medium instances).
     * Figure 4: `fig4_front_projections_M1.pdf` (2D trade-off projections on instance $M_1$).
     * Figure 5: `fig5_cd_diagram.pdf` (Demšar Critical Difference diagram with $\text{CD} = 2.7109$).
  4. **Update Section 6 Textual Discussion:**
     * **Exact Solvers:** MILP achieves high hypervolume ($0.91$) on Small and Medium instances, but requires $4,360$ s and $4,544$ s average runtime, timing out on all medium instances. CP model achieves poor hypervolume ($0.22$ on Small, $0.06$ on Medium) with low feasibility rates ($60\%$ on Small, $20\%$ on Medium), demonstrating that lexicographic ordering fails to explore the 4-objective Pareto front.
     * **Metaheuristics:** NSGA-III and NSGA-II are the top-performing metaheuristics. On Small instances, NSGA-II ($0.803$) slightly edges NSGA-III ($0.797$). On Medium instances, NSGA-III ($0.148$) outperforms NSGA-II ($0.122$) with much higher feasibility ($93.3\%$ vs $73.3\%$). MOEA/D struggles severely with constraint handling on workforce allocation ($0.007$ on Medium, $0.000$ on Large, $0\%$ feasibility on Large).
     * **Heuristics:** Fast execution ($< 0.1$ s). List-Balance achieves remarkable performance on Large instances ($0.624$ relative HV, $100\%$ feasibility), outperforming metaheuristics which suffer from low feasibility rates ($40\%–46\%$) within the 600 s budget.
     * **NSGA-III vs NSGA-II Improvement:** Document the exact breakdown:
       - Across the 13 valid instances, NSGA-III achieves an average relative hypervolume improvement of **+38.04%** (median $-1.95\%$).
       - By regime: Small ($-0.71\%$), Medium (**+99.64%**), Large ($-0.03\%$).
       - Emphasize that reference-point decomposition in NSGA-III provided substantial gains in the medium scale regime where constraint satisfaction is challenging.
     * **Statistical Significance Interpretation:**
       - Reiterate that while the omnibus Friedman test firmly rejects $H_0$ ($p < 0.001$), post-hoc Nemenyi analysis reveals two overlapping cliques:
         * Clique 1: \{`nsga3`, `milp_eps`, `nsga2`, `list_balance`, `saga`, `greedy_cost`\}
         * Clique 2: \{`saga`, `greedy_cost`, `moead`, `cp_lex`\}
       - The pairwise difference between NSGA-III (3.07) and NSGA-II (3.27) ($\Delta R = 0.20$) is far smaller than $\text{CD} = 2.71$, hence not statistically significant.
     * **Sensitivity Analyses (S1, S2, S3):** Add discussion of sensitivity checks from `stats/sensitivity_S1.json` (complete-case $N=10$) and `stats/sensitivity_S2.json` (without exact solvers $N=15, k=6$), confirming solver ranking robustness.
* **Relevant Source Files:**  
  - `results/official_run/paper_tables/table3_metrics.tex`
  - `results/official_run/paper_tables/table4_ranks.tex`
  - `results/official_run/report/figures/fig2_runtime_scaling.*`
  - `results/official_run/report/figures/fig3_hv_vs_runtime.*`
  - `results/official_run/report/figures/fig4_front_projections_M1.*`
  - `results/official_run/report/figures/fig5_cd_diagram.*`
  - `results/official_run/stats/stats_summary.json`
  - `results/official_run/stats/improvement_nsga3_vs_nsga2.json`
* **Claims to Remove/Revise/Qualify:**  
  - *REVISE:* Replace all placeholder numbers in text, tables, and captions with the verified values.
  - *QUALIFY:* Do not claim individual statistical superiority between solvers whose rank difference is $< \text{CD} = 2.71$.
* **Author Review Required:** Inspect and confirm all updated numbers in Section 6.

---

### Section 7: Limitations & Threats to Validity

* **Current Content:**  
  - Discusses dependence of IGD+ and $\varepsilon+$ on empirical reference fronts.
  - Brief discussion of synthetic instances.
* **What Needs to Be Updated:**  
  1. Add explicit discussion of the exact solver model divergence: MILP solves a linear MAD proxy, while CP solves a quantized true standard deviation model. Neither exact solver directly solves the continuous non-linear standard deviation objective ($f_2$).
  2. Discuss the Large regime exact solver omission (`not_run`) as a practical computational limitation.
  3. Discuss the sensitivity of metaheuristic feasibility rates to scale and the 600 s wall-clock budget cap.
* **Approved Implementation / Verified Result:**  
  - Content aligned with `docs/RESEARCH_SPECIFICATION.md` §7 and `docs/audit/FINAL_AUDIT_REPORT.md`.
* **Relevant Source Files:**  
  - `docs/RESEARCH_SPECIFICATION.md` §7
  - `docs/REPRODUCIBILITY.md` §11
* **Claims to Remove/Revise/Qualify:** None; strengthens scientific rigor.
* **Author Review Required:** Author review of limitations section.

---

### Section 8: Conclusion and Future Work

* **Current Content:**  
  - Summarizes the benchmarking framework.
  - Repeats preliminary numerical claims.
* **What Needs to Be Updated:**  
  1. Update numerical summary in the conclusion to match verified results.
  2. Emphasize the core recommendation: Exact scalarization (MILP) for small-scale applications where optimality is paramount; NSGA-III for medium-scale multi-objective trade-offs; and prioritized constructive heuristics (List-Balance) for large-scale real-time workforce allocation.
  3. Outline future work: Matheuristics combining List-Balance initializations with local search; dynamic and stochastic workforce demand.
* **Approved Implementation / Verified Result:**  
  - Summary fully harmonized with verified findings.
* **Relevant Source Files:** `reports/phase-15.md`, Section 6.
* **Claims to Remove/Revise/Qualify:** Update summary claims to match Section 6.
* **Author Review Required:** Author approval of conclusion text.

---

### Section 9: References

* **Current Content:**  
  - Reference list containing 15 references.
  - Audit identified defects in references 4, 13, 14 (incorrect titles/authors), references 7 and 10 (unverified), and reference 15 (uncited).
* **What Needs to Be Updated:**  
  - Correct citations and metadata as cataloged in `RESEARCH_SPECIFICATION.md` §8:
    * Ref [4]: Fix title and author names.
    * Ref [13]: Fix title and conference metadata.
    * Ref [14]: Fix journal metadata.
    * Ref [15]: Cite properly in text (e.g. in related work on metaheuristics) or remove.
    * Verify DOIs and publication years.
* **Relevant Source Files:**  
  - `docs/RESEARCH_SPECIFICATION.md` §8
  - `docs/audit/PAPER_TRACEABILITY.md` §G (Item 55)
* **Author Review Required:** Author must inspect and confirm reference corrections.

---

## 3. List of Unresolved Issues and Author Decisions Required

Before editing `BenchZero.docx`, the following decisions and confirmations are required from the author:

1. **Author Affiliations & Ordering:**  
   Confirm the exact spelling, order, and corresponding author email address in the front matter.
2. **Acceptance of Revised Mathematical Wording (Section 3):**  
   Confirm adoption of the approved replacement text in `audit/PAPER_PATCH_D1.md` (defining skill-capacity $s_{ik}$ and team shortfall $f_3$) and `MATHEMATICAL_MODEL.md` (defining dimensionless $f_4$ and replacing the NP-hardness proof).
3. **Reference List Clean-Up:**  
   Confirm whether uncited reference [15] (*"Metaheuristics is all you need"*) should be integrated into Section 2.2 or removed, and approve corrections to references [4], [13], and [14].
4. **Adoption of Publication LaTeX Tables & Figures:**  
   Confirm whether the final paper will be prepared directly in Microsoft Word (`BenchZero.docx`) using Word tables generated from `report/tables/*.md` and embedded PNGs, or if the author plans to compile a LaTeX manuscript using `paper_tables/*.tex` and vector PDFs.

---

## 4. Verification & Integrity Checklist

- [x] All 240 benchmark records reconciled and accounted for.
- [x] Stale status counts in `reports/phase-15.md` corrected to 150/43/37/10/0.
- [x] Recomputed statistics match `stats_summary.json` to $< 10^{-6}$ error.
- [x] Zero numbers fabricated; all numbers map to verified outputs.
- [x] NSGA-III vs NSGA-II calculation method and lack of pairwise statistical significance explicitly clarified.
- [x] `BenchZero.docx` remains completely unmodified pending author plan approval.
