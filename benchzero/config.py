"""Global configuration constants loaded from configs/instances.json."""

import json
import pathlib

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_CONFIG_PATH = _ROOT / "configs" / "instances.json"

def load_config() -> dict:
    """Load the frozen experiment configuration."""
    with open(_CONFIG_PATH, "r") as f:
        return json.load(f)

# ── Experiment defaults (also available as module-level constants) ────────────
_cfg = load_config()
_exp = _cfg["experiment"]

# Penalty weight for f4 (constraint violation)
LAMBDA_PENALTY: float = _exp["lambda_penalty"]

# Time budgets
META_BUDGET_S: float = _exp["meta_budget_seconds"]
EXACT_BUDGET_S: float = _exp["exact_budget_seconds"]

# Metaheuristic hyperparameters
META_POP: int = _exp["meta_population"]
META_GEN: int = _exp["meta_generations"]
SBX_PC: float = _exp["sbx_pc"]
SBX_ETA: float = _exp["sbx_eta"]
PM_ETA: float = _exp["pm_eta"]

# ε-constraint grid
EPS_GRID_SIZE: int = _exp["epsilon_grid_size"]
EPS_DELTA: float = _exp["epsilon_delta"]

# Reference point offset for HV
HV_REF_OFFSET: float = _exp["hv_ref_offset"]

# MOEA/D
MOEAD_NEIGHBOURS: int = _exp["moead_neighbours"]

# SA-GA
SAGA_T0_FACTOR: float = _exp["saga_T0_factor"]
SAGA_ALPHA: float = _exp["saga_alpha"]

# Seeds for stochastic solvers
STOCHASTIC_SEEDS: list[int] = _exp["stochastic_seeds"]

# Parallelism
PARALLEL_WORKERS: int = _exp["parallel_workers"]

# Whether to run exact solvers on large instances
EXACT_ON_LARGE: bool = _exp["exact_on_large"]
