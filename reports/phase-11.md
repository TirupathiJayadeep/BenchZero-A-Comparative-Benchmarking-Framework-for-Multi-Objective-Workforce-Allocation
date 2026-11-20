# Phase 11 Implementation Report — Benchmark Runner, Storage, Manifest, Logging, and CLI

## 1. Executive Summary

Phase 11 completes the full benchmark execution infrastructure for BenchZero, including:
1. Deterministic job matrix construction (`benchzero/benchmark/jobs.py`) with support for the 240 canonical records (230 executable + 10 pre-filtered `NOT_RUN` records).
2. Atomic raw on-disk storage (`benchzero/benchmark/storage.py`) providing bit-exact roundtrips for binary decision matrices $X$, objective vectors $F$, and feasibility flags, alongside structured JSON metadata.
3. Structured JSON-lines run telemetry (`benchzero/benchmark/logging_setup.py`).
4. Full reproducibility manifest and integrity verification (`benchzero/benchmark/manifest.py`) capturing hardware specifications, package versions, environment variables, git commit state, and approved decisions.
5. Multi-threaded numerical isolation and process runner (`benchzero/benchmark/runner.py`) with unhandled exception containment and resume capabilities.
6. Unified command-line interface (`benchzero/cli.py` and `benchzero/__main__.py`) implementing `generate`, `run`, `metrics`, and `all`.

---

## 2. Dry-Run Verification (AC-P11-4)

Command: `python -m benchzero run --config configs/experiment.json --dry-run`

```
BenchZero Benchmark Dry-Run Table (Profile: official)
======================================================================
Solver          Family          Executable   NOT_RUN    Total Records
----------------------------------------------------------------------
cp_lex          exact           10           5          15
greedy_cost     heuristic       15           0          15
list_balance    heuristic       15           0          15
milp_eps        exact           10           5          15
moead           metaheuristic   45           0          45
nsga2           metaheuristic   45           0          45
nsga3           metaheuristic   45           0          45
saga            metaheuristic   45           0          45
----------------------------------------------------------------------
TOTAL                           230          10         240
======================================================================
Summary: 240 records total (230 executable + 10 NOT_RUN).
```

Per-solver counts strictly match the matrix defined in `BENCHMARK_DESIGN.md` §5.

---

## 3. Instance Generation & Fingerprint Verification (AC-P11-3)

Command: `python -m benchzero generate`

All 15 problem instances ($S_1$–$S_5$, $M_1$–$M_5$, $L_1$–$L_5$) were generated and verified against `configs/golden_fingerprints.json` with 100% SHA-256 match and exit code 0:

| ID | Regime | n | m | K | SHA-256 Fingerprint | Golden Status |
|---|---|---|---|---|---|---|
| S1 | small | 10 | 3 | 5 | `2c202b572cfe09cb69fc3c3ad389e52924fe56b928c1d80691a54c9b23fb090f` | **MATCH** |
| S2 | small | 10 | 5 | 5 | `d5260fef1c3b5b0f92a4c0f7b533810dcd2a806a867b48fc9179a28e1aa922a2` | **MATCH** |
| S3 | small | 25 | 8 | 5 | `659f0fc70a3f2076fd44a97c3a6c7e682228a012152058e442079c07ef8f20d2` | **MATCH** |
| S4 | small | 25 | 12 | 5 | `fd05ab5e63c907b174cc4bfca7cc2b14db12c6b9ac627ee0379058bcd9ca17c7` | **MATCH** |
| S5 | small | 50 | 15 | 5 | `66bfd75a10bb12bb2dfb637ee688c46cdde7f5c7218a0f5c8e92a15b9b013d57` | **MATCH** |
| M1 | medium | 100 | 20 | 5 | `0b8eb205aa4ff82c7756a5f5f8f994546947d928ceb483f49bfa51163b0361a0` | **MATCH** |
| M2 | medium | 100 | 25 | 5 | `ca3ed75c89e82e3e692fe2d2d33ff0acb708692f72f33ce8c6fab65020b1a78d` | **MATCH** |
| M3 | medium | 200 | 25 | 5 | `54597e534185447c06191617b373f9b5818449e68b57c402b0cf8766156eccfc` | **MATCH** |
| M4 | medium | 200 | 30 | 5 | `4ecdf01b891e08c71b65532f58136acf92b8bc4ef607d13489cbcfe6f1539340` | **MATCH** |
| M5 | medium | 200 | 40 | 5 | `b9294aff59dc98244f14ed8910b7964e439d46809ee130450e092cb300fda706` | **MATCH** |
| L1 | large | 300 | 30 | 5 | `9bacf048b7db6f5ec13dd01a0721f143eb634edebe70ec35317adde3d24dea48` | **MATCH** |
| L2 | large | 300 | 35 | 5 | `c9a45e41e710a22b49b20d0b13d7d63e04ede8383fe8f36d0045f569e94edf7b` | **MATCH** |
| L3 | large | 500 | 35 | 5 | `016f62645d6b5892bb7258a7ff2d27d53811eb6979e8b065936f54565c29b923` | **MATCH** |
| L4 | large | 500 | 40 | 5 | `3f291ef8ded82f83cacaa1b5767b472732d95173450d2f53e2f1b2449c1a3b91` | **MATCH** |
| L5 | large | 500 | 40 | 5 | `7320d2f75b1f2c7d5a9f916abf5e7aa1a44f6d7cce595d46511453db15974e1c` | **MATCH** |

---

## 4. Test Matrix & Acceptance Criteria

| ID | Test Description | Status |
|---|---|---|
| **IN-02** | Storage round trip: `load_run(save_run(r))` reproduces $X$, $F$, `feasible` bit-exact and identical JSON | **PASSED** |
| **IN-03** | Atomic writes: simulated write crash leaves no partial final file or leftover temp files | **PASSED** |
| **IN-04** | Solver exceptions convert into `RunStatus.ERROR`, do not abort the runner, and exit with code 3 | **PASSED** |
| **IN-05** | `--resume` skips completed runs (mtimes unchanged) and executes missing jobs | **PASSED** |
| **IN-06** | `NOT_RUN` records written for exact solvers on large instances without calling solver backend | **PASSED** |
| **IN-07** | Deterministic job order as a function of `job_order_seed` | **PASSED** |
| **IN-08** | Metrics recomputation from stored runs is deterministic (byte-identical `metrics.csv`) | **PASSED** |
| **IN-10** | Manifest schema validation per `REPRODUCIBILITY.md` §3 including all 15 fingerprints | **PASSED** |
| **AC-P11-2** | Full contract tests SV-01 through SV-07 pass across **all eight** solver keys | **PASSED** |
| **AC-P11-3** | `benchzero generate` prints 15 fingerprints matching golden file | **PASSED** |
| **AC-P11-4** | `benchzero run --dry-run` outputs 240 records (230 executable + 10 NOT_RUN) | **PASSED** |

**Phase 11 Gate Status: FULLY SATISFIED (AC-P11-1 through AC-P11-4 PASS).**
