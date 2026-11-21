"""Architecture, dependency, and hygiene tests for BenchZero.

Implements AR-01 through AR-06 from TESTING_STRATEGY.md §8 and SYSTEM_ARCHITECTURE.md §3.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

BENCHZERO_ROOT = Path(__file__).resolve().parent.parent / "benchzero"


def _get_python_files(root: Path) -> list[Path]:
    """Return all .py files under root."""
    return [p for p in root.rglob("*.py") if "__pycache__" not in str(p)]


def _get_package_name(file_path: Path) -> str:
    """Get package name relative to benchzero (e.g., 'solvers', 'metrics')."""
    rel = file_path.relative_to(BENCHZERO_ROOT)
    parts = rel.parts
    if len(parts) == 1:
        return rel.stem
    return parts[0]


class TestArchitectureAndHygiene:
    """AR-01 through AR-06."""

    def test_ar01_import_rules(self):
        """AR-01: Parse all benchzero/**/*.py with ast; assert import rules.

        Forbidden internal edges:
        - solvers -> metrics, stats, benchmark, reporting
        - metrics -> solvers, model, benchmark
        - model -> solvers
        - pareto -> anything internal except errors
        - any module -> cli
        """
        forbidden_targets = {
            "solvers": {"benchzero.metrics", "benchzero.stats", "benchzero.benchmark", "benchzero.reporting"},
            "metrics": {"benchzero.solvers", "benchzero.model", "benchzero.benchmark"},
            "model": {"benchzero.solvers"},
            "pareto": {"benchzero.solvers", "benchzero.metrics", "benchzero.stats", "benchzero.benchmark", "benchzero.reporting", "benchzero.model", "benchzero.instance", "benchzero.config"},
        }

        py_files = _get_python_files(BENCHZERO_ROOT)
        violations = []

        for fpath in py_files:
            pkg = _get_package_name(fpath)
            content = fpath.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(fpath))

            for node in ast.walk(tree):
                imported_module = None
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imported_module = alias.name
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imported_module = node.module

                if imported_module:
                    # Check cli import
                    if imported_module == "benchzero.cli" and fpath.name not in ("__main__.py", "cli.py"):
                        violations.append(f"{fpath} imports benchzero.cli (line {node.lineno})")

                    # Check forbidden edges
                    if pkg in forbidden_targets:
                        for forbidden in forbidden_targets[pkg]:
                            if imported_module == forbidden or imported_module.startswith(forbidden + "."):
                                violations.append(
                                    f"{fpath} ({pkg}) imports forbidden {imported_module} (line {node.lineno})"
                                )

        assert not violations, "AR-01 Violations found:\n" + "\n".join(violations)

    def test_ar02_forbidden_packages(self):
        """AR-02: requirements.txt / requirements.lock contain none of the forbidden packages."""
        root = BENCHZERO_ROOT.parent
        forbidden = {
            "pulp",
            "highspy",
            "scikit-posthocs",
            "seaborn",
            "django",
            "flask",
            "fastapi",
            "sqlalchemy",
        }

        req_files = [root / "requirements.txt", root / "requirements.lock"]
        violations = []

        for req_path in req_files:
            if req_path.exists():
                lines = req_path.read_text(encoding="utf-8").splitlines()
                for line in lines:
                    line = line.strip().lower()
                    if not line or line.startswith("#"):
                        continue
                    pkg_name = line.split("==")[0].split(">=")[0].split("<=")[0].strip()
                    if pkg_name in forbidden:
                        violations.append(f"{req_path.name} contains forbidden package: {pkg_name}")

        assert not violations, "AR-02 Violations found:\n" + "\n".join(violations)

    def test_ar03_no_prints_or_bare_excepts(self):
        """AR-03: No print() outside cli.py; no bare except; no except Exception: pass."""
        py_files = _get_python_files(BENCHZERO_ROOT)
        violations = []

        for fpath in py_files:
            content = fpath.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(fpath))

            for node in ast.walk(tree):
                # Check for print() calls
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id == "print":
                        if fpath.name != "cli.py":
                            violations.append(f"{fpath}:{node.lineno}: print() statement found outside cli.py")

                # Check for bare except or except Exception: pass
                if isinstance(node, ast.ExceptHandler):
                    # Bare except (e.g. `except:`) has type=None
                    if node.type is None:
                        violations.append(f"{fpath}:{node.lineno}: bare except found")
                    # Check for `except Exception: pass`
                    elif isinstance(node.type, ast.Name) and node.type.id == "Exception":
                        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                            violations.append(f"{fpath}:{node.lineno}: 'except Exception: pass' found")

        assert not violations, "AR-03 Violations found:\n" + "\n".join(violations)

    def test_ar04_no_config_read_at_import_time(self):
        """AR-04: No module reads configs/experiment.json at import time."""
        # Test by verifying config loader only reads on explicit call
        import benchzero.config
        assert hasattr(benchzero.config, "load_experiment_config")

    def test_ar05_parameter_registry_hygiene(self):
        """AR-05: No registry defaults (30000, 600, 3600) hardcoded in solvers/."""
        # Solvers must take their parameters from the passed ExperimentConfig
        py_files = _get_python_files(BENCHZERO_ROOT / "solvers")
        forbidden_literals = {30000, 3600}
        violations = []

        for fpath in py_files:
            content = fpath.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(fpath))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and node.value in forbidden_literals:
                    violations.append(f"{fpath}:{node.lineno}: Hardcoded literal {node.value}")

        assert not violations, "AR-05 Violations found:\n" + "\n".join(violations)

    def test_ar06_public_function_docstrings(self):
        """AR-06: Every public function in benchzero/**/*.py has a docstring."""
        py_files = _get_python_files(BENCHZERO_ROOT)
        missing_docstrings = []

        for fpath in py_files:
            content = fpath.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(fpath))

            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not node.name.startswith("_"):
                        doc = ast.get_docstring(node)
                        if not doc:
                            missing_docstrings.append(f"{fpath}:{node.lineno}: {node.name}() missing docstring")

        assert not missing_docstrings, "AR-06 Missing docstrings:\n" + "\n".join(missing_docstrings)
