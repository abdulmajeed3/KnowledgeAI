"""Logging configuration for KnowledgeAI."""

from __future__ import annotations

import logging
import sys


def configure_logging(log_level: str = "INFO") -> None:
    """Configure root logger and suppress noisy third-party loggers."""
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        stream=sys.stdout,
        force=True,
    )

    # Reduce noise from libraries
    for noisy in (
        "uvicorn.access",
        "multipart",
        "httpx",
        "httpcore",
        "asyncio",
        "sqlalchemy.engine",
        "sqlalchemy.pool",
        "alembic",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # Keep uvicorn error logger at WARNING or above
    logging.getLogger("uvicorn.error").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
