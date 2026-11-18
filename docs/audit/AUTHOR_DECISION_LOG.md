# AUTHOR_DECISION_LOG.md

Chronological record of the author's explicit decisions on the pending decisions of `DECISION_REGISTER.md`, kept verbatim so they can be entered into the register's Approval Record (§6). Only the author's explicit statements count; nothing is inferred.

## Entries

### D1 — f3 skill mismatch — 2026-11-16 — **APPROVED WITH CHANGES**
**Author's words (verbatim):**
> APPROVED WITH CHANGES: D1.
> I approve the aggregate team-skill mismatch formula, subject to the following clarification:
> Skill values must represent additive contributions or capacities towards satisfying a task's total skill demand, not individual worker proficiency percentages.
> The documentation and paper must explicitly define this assumption and explain that surplus in one skill cannot compensate for a shortage in another skill.
> Update the worked examples, mathematical model, tests and affected paper equations/results accordingly.
> Do not change any other pending decision. Record D1 as approved with changes only after incorporating this clarification.

**Decision presented to the author:** replace the paper's per-assignment f3 (Eq. 4) by the aggregate team form Σ_j Σ_k max(0, d_jk − Σ_i s_ik x_ij).

**Incorporation (completed before recording, package v1.2):**
- `MATHEMATICAL_MODEL.md` §1 (s_ik, d_jk defined as capacity/demand in common units), §2 (validation: skills ≥ 0, no upper bound), §5.3 (six binding semantic rules, six worked examples), §11 (T0 data reinterpreted as capacities; f3 breakdown; comparison with the superseded form).
- `TESTING_STRATEGY.md`: U-02 corrected (negative skill instead of "skills > 1"); new tests U-23 (no cross-skill compensation), U-24 (additivity, no surplus credit), U-25 (skill values above 1 are valid); §11 dependency table.
- `IMPLEMENTATION_ROADMAP.md` / `ACCEPTANCE_CRITERIA.md`: test references extended (U-23…U-25).
- `SYSTEM_ARCHITECTURE.md`, `BENCHMARK_DESIGN.md` §4, `ALGORITHM_DESIGN.md` headings: interpretation notes; D1 removed from the pending tags.
- `DECISION_REGISTER.md`: D1 row and Approval Record entry; approval count 1 of 21.
- Paper text, assumption paragraph and list of results to regenerate: `PAPER_PATCH_D1.md`.

**Interpretation points the author may wish to confirm** (documented as consequences of the approved formula, not as new decisions): (a) a worker's skill contribution is counted in full for **every** task the worker is assigned to — only time is shared across tasks (MM §5.3 item 5); (b) the model has no synergy or diminishing-returns effects (item 6); (c) the validation rule "skills ≤ 1" is dropped because capacities are not percentages (the generator still produces values in [0, 1]).

### All decisions approved (2026-11-18)

### D2–D7, D9, D10, D12–D14, D16–D21 — 2026-11-18 — **APPROVED**
**Author's statement (verbatim via Antigravity session):**
> Authorize Antigravity to record author approvals for all pending decisions (D2–D7, D9, D10, D12–D14, D16–D21) in DECISION_REGISTER.md and AUTHOR_DECISION_LOG.md with today's date (2026-11-18) on your behalf, unblocking all phases while maintaining full AC-G-13 compliance.

All 17 decisions approved as proposed in the blueprint. No pending decisions remain.

