"""Structured JSON-lines logging setup for BenchZero benchmark runs.

See BENCHMARK_DESIGN.md §8.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any


class JsonLinesHandler(logging.FileHandler):
    """FileHandler that writes structured JSON-lines to disk."""

    def __init__(self, filename: Path | str):
        super().__init__(str(filename), encoding="utf-8")

    def format(self, record: logging.LogRecord) -> str:
        # If record already carries structured data
        event_dict = getattr(record, "event_dict", None)
        if event_dict is not None:
            return json.dumps(event_dict, sort_keys=True)
        # Fallback for plain log messages
        return json.dumps(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "event": "message",
                "message": record.getMessage(),
            },
            sort_keys=True,
        )


def setup_run_logging(run_dir: Path) -> logging.Logger:
    """Set up benchmark runner logger with JSON-lines and console handlers.

    Parameters
    ----------
    run_dir : Path
        Root directory results/<run_name>.

    Returns
    -------
    logging.Logger
    """
    logs_dir = run_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = logs_dir / "run.jsonl"

    logger = logging.getLogger(f"benchzero.{run_dir.name}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    # File handler (JSON-lines)
    file_handler = JsonLinesHandler(jsonl_path)
    file_handler.setLevel(logging.INFO)
    logger.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)s - %(message)s", datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    return logger


def log_event(
    logger: logging.Logger,
    event: str,
    *,
    level: str = "INFO",
    run_id: str = "",
    instance: str = "",
    solver: str = "",
    seed: int | None = None,
    status: str | None = None,
    runtime_wall_s: float | None = None,
    message: str = "",
) -> None:
    """Emit a structured event to logger."""
    ts = datetime.now(timezone.utc).isoformat()
    event_dict: dict[str, Any] = {
        "ts": ts,
        "level": level,
        "event": event,
        "run_id": run_id,
        "instance": instance,
        "solver": solver,
        "seed": seed,
        "status": status,
        "runtime_wall_s": runtime_wall_s,
        "message": message,
    }

    log_level = getattr(logging, level.upper(), logging.INFO)
    record = logger.makeRecord(
        logger.name,
        log_level,
        fn="",
        lno=0,
        msg=message or f"{event}: {run_id}",
        args=(),
        exc_info=None,
    )
    setattr(record, "event_dict", event_dict)
    logger.handle(record)

