"""Tests for benchzero.errors — exception hierarchy."""

import pytest
from benchzero.errors import (
    BenchZeroError,
    ConfigError,
    InstanceValidationError,
    InstanceGenerationError,
    StructuralViolationError,
    StorageError,
    MetricsError,
    StatsError,
    ReportError,
    SolverError,
)


class TestExceptionHierarchy:
    """All custom exceptions inherit from BenchZeroError."""

    @pytest.mark.parametrize("exc_class", [
        ConfigError,
        InstanceValidationError,
        InstanceGenerationError,
        StructuralViolationError,
        StorageError,
        MetricsError,
        StatsError,
        ReportError,
        SolverError,
    ])
    def test_subclass_of_benchzero_error(self, exc_class):
        assert issubclass(exc_class, BenchZeroError)

    @pytest.mark.parametrize("exc_class", [
        ConfigError,
        InstanceValidationError,
        InstanceGenerationError,
        StructuralViolationError,
        StorageError,
        MetricsError,
        StatsError,
        ReportError,
        SolverError,
    ])
    def test_catchable_as_benchzero_error(self, exc_class):
        with pytest.raises(BenchZeroError):
            raise exc_class("test message")

    def test_benchzero_error_is_exception(self):
        assert issubclass(BenchZeroError, Exception)

    def test_message_preserved(self):
        msg = "instance S1: cost shape (9,) != (10,)"
        err = InstanceValidationError(msg)
        assert str(err) == msg

