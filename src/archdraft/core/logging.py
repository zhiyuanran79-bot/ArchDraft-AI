"""Structured logging for ArchDraft-AI, replacing all print() statements."""

import logging
import sys

_initialized = False


def setup_logging(level: str = "INFO", json_format: bool = False) -> None:
    """Configure root logger for ArchDraft-AI.

    Args:
        level: One of DEBUG, INFO, WARNING, ERROR, CRITICAL.
        json_format: If True, emit machine-parseable JSON lines (structured).
    """
    global _initialized
    if _initialized:
        return

    fmt = (
        '{"time":"%(asctime)s","name":"%(name)s","level":"%(levelname)s","msg":"%(message)s"}'
        if json_format
        else "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt, datefmt="%H:%M:%S"))

    root = logging.getLogger("archdraft")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.addHandler(handler)
    root.propagate = False

    # Quiet noisy libraries
    for lib in ("httpx", "matplotlib", "ezdxf", "PIL", "httpcore"):
        logging.getLogger(lib).setLevel(logging.WARNING)

    _initialized = True


def get_logger(name: str) -> logging.Logger:
    """Get a sub-logger under the archdraft namespace.

    Usage in each module::

        from archdraft.core.logging import get_logger
        logger = get_logger(__name__)
    """
    setup_logging()
    return logging.getLogger(f"archdraft.{name.replace('archdraft.', '')}")
