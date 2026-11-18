"""BenchZero exception hierarchy.

Every exception carries the offending field, file or instance id in its message.
See SYSTEM_ARCHITECTURE.md §7.
"""


class BenchZeroError(Exception):
    """Base exception for all BenchZero errors."""


class ConfigError(BenchZeroError):
    """Raised for configuration loading or validation problems."""


class InstanceValidationError(BenchZeroError):
    """Raised when a WAPInstance fails validation checks."""


class InstanceGenerationError(BenchZeroError):
    """Raised when the instance generator cannot produce a feasible instance."""


class StructuralViolationError(BenchZeroError):
    """Raised when a solution matrix violates C2 (availability) or C4 (integrality).

    This indicates a programming bug, not a "bad solution".
    """


class StorageError(BenchZeroError):
    """Raised for missing, corrupt or unreadable storage files."""


class MetricsError(BenchZeroError):
    """Raised for errors in metric computation."""


class StatsError(BenchZeroError):
    """Raised for errors in statistical analysis."""


class ReportError(BenchZeroError):
    """Raised for errors in report generation."""


class SolverError(BenchZeroError):
    """Raised for exact-solver backend failures that are not status codes."""

