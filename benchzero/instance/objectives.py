"""Backward-compatibility shim for benchzero.instance.objectives.

Delegates all calls to the canonical benchzero.model.objectives and
benchzero.model.feasibility modules.
"""

from __future__ import annotations

from benchzero.model.objectives import (
    f1_total_cost,
    f2_workload_imbalance,
    f3_skill_mismatch,
    f4_constraint_violation,
    evaluate,
    evaluate_batch,
)
from benchzero.model.feasibility import (
    check_structure,
    is_feasible,
    feasibility_report,
)

__all__ = [
    "f1_total_cost",
    "f2_workload_imbalance",
    "f3_skill_mismatch",
    "f4_constraint_violation",
    "evaluate",
    "evaluate_batch",
    "check_structure",
    "is_feasible",
    "feasibility_report",
]
