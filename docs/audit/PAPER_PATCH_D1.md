# PAPER_PATCH_D1.md — text to change in `BenchZero.docx` after the approval of D1 (with changes)

`BenchZero.docx` has **not** been edited. Reasons: it is the author's document; the same Section 3 still depends on pending decisions (D2, D4, …); and the results it reports cannot be updated until the framework has been implemented and run (no number may be typed in by hand). Below are the exact replacements for the parts D1 touches. Say so if you want them applied to a revised copy of the Word file in one pass after all decisions are settled.

## 1. Section 3, parameter definitions (the defining sentence is garbled in the current file)
Replace the passage that introduces worker and task parameters (it currently reads "…Each worker i ∈ … K, such that M_i is the number of resources… machine…") by:

> Each worker i ∈ W has an hourly cost ρ_i, a capacity c_i (the maximum total working hours in the planning horizon), an availability indicator A_ij ∈ {0, 1} for every task j, and a **skill-capacity vector s_i ∈ ℝ^K_{≥0}**, where s_ik is the **additive contribution, in units of skill k, that worker i brings towards the demand of any task requiring skill k**. Each task j ∈ T has a **total skill-demand vector d_j ∈ ℝ^K_{≥0} expressed in the same units**, a duration h_j > 0 and a minimum staffing level r_j ∈ ℤ_{>0}.

(The cost/capacity notation fix and removal of the "machine" wording are already on the author's list in `RESEARCH_SPECIFICATION.md` §8; only the skill sentences are D1.)

## 2. Objective O3 and Eq. (4)
Replace "(O3) Skill mismatch, punish assignments with a failure to meet the demands of the task; failure norm:" and Eq. (4) by:

> (O3) **Skill mismatch** — the part of each task's total skill demand that the assigned team does not cover, summed over tasks and skills:
>
> f₃(X) = Σ_{j∈T} Σ_{k=1}^{K} max( 0, d_jk − Σ_{i∈W} s_ik x_ij ).  (4)

LaTeX: `f_3(X)=\sum_{j\in T}\sum_{k=1}^{K}\max\Bigl(0,\;d_{jk}-\sum_{i\in W}s_{ik}\,x_{ij}\Bigr)`

## 3. New paragraph directly after Eq. (4) — the explicit assumption required by the author
> **Interpretation of skill values.** The values s_ik are *additive capacities*, not individual proficiency percentages: s_ik = 0.6 means that worker i contributes 0.6 units of skill k, not that the worker is "60 % competent". The contributions of all workers assigned to a task add up, so two workers with s_ik = 0.6 together supply 1.2 units. The shortfall is evaluated separately for every task and skill; **a surplus in one skill cannot compensate a shortage in another skill**, and a surplus beyond the demand earns no credit. A worker's skill contribution counts in full for each task to which the worker is assigned — the resource shared across tasks is the worker's time (capacity constraint), not skill. The model assumes no synergy or diminishing returns within a team.

## 4. Optional worked example for the paper (verified numbers)
Demand d = (1, 1): specialists (1, 0) and (0, 1) → f₃ = 0; two workers (1, 0) and (1, 0) → supply (2, 0), f₃ = 1 (the surplus in skill 1 does not cover skill 2); one worker (0.6, 0.6) → 0.8; two workers (0.6, 0.6) → 0; nobody → 2.

## 5. Other passages of the paper to adjust
- Generator description ("skill dispersion (log-normal), demand dispersion (log-normal)"): add "skill and demand values are capacities in common units".
- Contribution 1 and the abstract ("skill mismatch"): wording remains valid; no change required.
- NP-hardness proof: the reduction sets d_j = 0 (so f₃ ≡ 0), which is consistent with the new definition (`MATHEMATICAL_MODEL.md` §9).
- Remove from the text any statement that treats s as a proficiency level or probability.

## 6. Results and claims that depend on f3 and must be regenerated (do **not** edit by hand)
f₃ is one of the three Pareto objectives, so **every** reported quality number changes: all hypervolume, IGD⁺, additive-ε and spread values (Table 3 and the narrative), the mean ranks, Friedman statistic and critical difference (Table 4, Figure 5), the Pareto projections (Figure 4), the runtime–quality plot (Figure 3), exact-solver runtimes and optimality statements (the exact models use the new f3; Figure 2, Table 3), and every sentence that quotes them in the abstract, results, discussion and conclusion (including "6.1 %", "runtime variance", "up to 50–100 workers"). Mark them `[TO BE REGENERATED]` until the official run exists; replace them only with values from `stats_summary.json`.
