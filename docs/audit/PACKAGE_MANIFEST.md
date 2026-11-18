# PACKAGE_MANIFEST.md

**BenchZero documentation package — version 1.2 (D1 approved with changes), generated 2026-11-16.**

This is the **only canonical version**. Verify every hash before use. The manifest cannot contain its own hash.

## 1. Canonical documents (13) — the authoritative specification set

| # | File | Bytes | SHA-256 |
|---|---|---|---|
| 1 | `ANTIGRAVITY_MASTER_INSTRUCTIONS.md` | 11567 | `1df54e155354852a71f1b37f7e2b605d873c110bc715254f3b92297927320317` |
| 2 | `DECISION_REGISTER.md` | 17815 | `883060a8e5b57aa06815299bdd38cc3299ecfdbdf3c41f59d4ca795ce1dcd733` |
| 3 | `RESEARCH_SPECIFICATION.md` | 9812 | `7905285ace4ec3c9b0ee05f85d08c61293ef1718af6484b8f9182331ad394ede` |
| 4 | `MATHEMATICAL_MODEL.md` | 15660 | `0ce7e1843d2c347326c504b87fb565f25d189bef889c3441ba076963b5bba12d` |
| 5 | `SYSTEM_ARCHITECTURE.md` | 18518 | `e3a500fb0462ae589f58bd6c693e007a9f161bff35ce64247db3e6153ae03caa` |
| 6 | `ALGORITHM_DESIGN.md` | 23914 | `8a907ebb29218e4fc8a7b124ad9c33487a0a14b3cf6eaf96df7ddb4189df90e3` |
| 7 | `PARETO_METRICS.md` | 10613 | `4afeac9c8dcda9a1599d3f5935b8699f261378483ff861c00ea6363f2b1d127b` |
| 8 | `BENCHMARK_DESIGN.md` | 15283 | `8d7f43702089a6b641139bbd098e244d5bc6f985555bd2804f943608e3071d90` |
| 9 | `STATISTICAL_ANALYSIS.md` | 9667 | `7e406cbbe68f06bd3f2638c28734af34f06480c0368c5216a0847ce6990407ca` |
| 10 | `TESTING_STRATEGY.md` | 21401 | `6334c7f2e377c35c2ca33fcf754d3b4b848e58059f5f3eea3be6932e578ec440` |
| 11 | `IMPLEMENTATION_ROADMAP.md` | 22471 | `01e9d0582ccb6508e23c7a5dd57387a81c981d3e6e8e864989a000e492b87d45` |
| 12 | `ACCEPTANCE_CRITERIA.md` | 10198 | `c97180e873015bb960464b7b3f45d1c509113892e5146f82c0fc5c758c672232` |
| 13 | `REPRODUCIBILITY.md` | 7326 | `418d352c7f2009d5995706e1310902d63bc6ffb9d8861cdb20e5e67c8597c566` |

## 2. Background / audit material (not specification)

| File | Bytes | SHA-256 |
|---|---|---|
| `audit/FINAL_AUDIT_REPORT.md` | 13929 | `8cb1ec9ec08741f3e76e0d9a0d8beb6e7a48a61c2b8b735cc1e32f1593f64ee7` |
| `audit/PAPER_TRACEABILITY.md` | 11594 | `7d3a2a7fefbb7bbca417567f1a2bbcbc1f3d0fe29233674a0c1fd1b750d37922` |
| `audit/HANDOFF_CHECKLIST.md` | 4718 | `2bffbe93ce45f7804762b48f7717d9d361f51f17bfbc9d9ab0601b21e215f8f7` |
| `audit/AUTHOR_DECISION_LOG.md` | 2872 | `b17e14b58eed96fa29ee1143edce28f45a4e36338df0500a62ed35e1d9d0989c` |
| `audit/PAPER_PATCH_D1.md` | 4531 | `4b9b07c39dbd7b5c764fbb2b009eb88f842379e0ab2cf891bcbb719d6d9936e5` |
| `audit/consistency_audit.py` | 7275 | `e9e2767ee8f85049fcda908de59e479238d8f4ff79b013a274614c1ee3f377f9` |

## 3. Superseded versions — must NOT be used

| Item | Why superseded |
|---|---|
| `BenchZero_Docs_v1.1.zip` / v1.1 folder | replaced by v1.2 (D1 approved with changes; model, tests, register, master instructions updated) |
| `files.zip` (4 documents) | earlier partial snapshot |
| `files__1_.zip` (12 documents, v1.0) | presented pending proposals as binding; see `audit/FINAL_AUDIT_REPORT.md` §4 |
| standalone `PARETO_METRICS.md` (v1.0) | superseded |

## 4. Approval status at this version

**1 of 21 decisions APPROVED** (D1, approved with changes, 2026-11-16); D8, D11 (mechanism) and D15 PAPER-DERIVED; **17 PENDING AUTHOR APPROVAL** — see `DECISION_REGISTER.md`. Any status change requires a dated author entry; the documentation team then issues a new version and manifest.

## 5. Verification commands

```
python audit/consistency_audit.py          # expect: TOTAL PROBLEMS: 0
sha256sum -c <(sed -n 's/^| [0-9]* | `\(.*\)` | [0-9]* | `\([0-9a-f]\{64\}\)` |$/\2  \1/p' audit/PACKAGE_MANIFEST.md)
```
