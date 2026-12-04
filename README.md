# BenchZero

**BenchZero: A Comparative Benchmarking Framework for Multi-Objective Workforce Allocation Across Exact, Heuristic, and Metaheuristic Solvers**

BenchZero is a reproducible Python benchmarking framework for the 4-objective Workforce Allocation Problem (WAP), evaluating exact solvers, constructive heuristics, and multi-objective metaheuristics under a unified adapter interface, common Pareto quality indicators, and non-parametric statistical validation.

## Repository Structure

```text
├── benchzero/                  # Core Python package
│   ├── cli.py                  # CLI entry point (`python -m benchzero ...`)
│   ├── config.py               # Immutable experiment configuration loader
│   ├── instance/               # WAP instance generator and SHA-256 fingerprinting
│   ├── model/                  # Objectives (f1–f4) and feasibility evaluation
│   ├── pareto/                 # Dominance checks and feasible Pareto archive
│   ├── solvers/                # Unified solver adapters:
│   │   ├── exact/              #   milp_eps (HiGHS via scipy), cp_lex (OR-Tools CP-SAT)
│   │   ├── heuristics/         #   greedy_cost, list_balance
│   │   └── meta/               #   nsga2, nsga3, moead, saga
│   ├── metrics/                # Reference front, normalization, HV, IGD+, eps+, spread
│   ├── stats/                  # Tie-corrected Friedman, Iman–Davenport, Nemenyi CD
│   ├── benchmark/              # Resumable job runner, manifest, SHA-256 verification
│   └── reporting/              # Publication tables (LaTeX/CSV/MD) and figures (PDF/PNG)
├── configs/
│   ├── experiment.json         # Approved experimental protocol configuration
│   └── instances.json          # 15 benchmark instances (S1–S5, M1–M5, L1–L5)
├── docs/                       # Canonical model specs, decision register, and audit docs
├── reports/
│   ├── BenchZero_final.docx    # Final revised & assembled research manuscript
│   ├── BenchZero_revised.docx  # Intermediate revised manuscript
│   ├── final_paper_revision_report.md  # QA & traceability report
│   └── phase-*.md              # Phase completion reports (Phases 00–15)
├── results/
│   └── official_run/           # Immutable official benchmark dataset (240 records)
└── tests/                      # Unit, integration, and architecture hygiene tests
```

## Installation

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

For exact environment reproduction of the official benchmark, use `requirements.lock`.

## Quick Start & Verification

```bash
# Run the automated test suite
python -m pytest

# Verify cryptographic SHA-256 integrity and recompute metrics/stats for the official run
python -m benchzero verify --run-dir results/official_run

# Run the end-to-end smoke pipeline
python -m benchzero all --smoke --out results/smoke_check
```

## Official Benchmark Summary (`results/official_run/`)

- **Benchmark Scope:** 15 instances (`S1`–`S5` with $n \in [10, 50]$, `M1`–`M5` with $n \in [100, 200]$, `L1`–`L5` with $n \in [300, 500]$; $m \in [3, 40]$ tasks; $K = 3$ skill dimensions) across 8 solvers (**240 total records**: 230 executed, 10 protocol-defined `not_run` for exact solvers on Large instances, 0 execution errors).
- **Omnibus Friedman Test:** $\chi_F^2 = 39.0938$ ($p = 1.88 \times 10^{-6}$), Iman–Davenport $F = 8.3044$ ($p = 6.24 \times 10^{-8}$), Nemenyi $\text{CD} = 2.7109$ ($\alpha = 0.05$).
- **Mean Friedman Ranks (by relative hypervolume):**
  1. `nsga3`: **3.07**
  2. `milp_eps` / `nsga2` (tied): **3.27**
  4. `list_balance`: **3.47**
  5. `saga`: **4.67**
  6. `greedy_cost`: **5.40**
  7. `moead`: **6.23**
  8. `cp_lex`: **6.63**
- **Integrity:** All 525 SHA-256 file hashes in `results/official_run/integrity.json` verified via `python -m benchzero verify --run-dir results/official_run`.
