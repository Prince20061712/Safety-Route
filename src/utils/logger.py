"""Logging configuration module for Smart Route Risk Advisor.

Provides structured logging setup loading from YAML configuration with fallback
to stream logging.
"""

from __future__ import annotations

import logging
import logging.config
from pathlib import Path
from typing import Optional

import yaml

_LOGGING_CONFIGURED: bool = False


def _setup_logging(
    config_path: Path = Path("configs/logging.yaml"),
) -> None:
    """Initialize logging configuration from YAML file.

    Args:
        config_path: Path to logging YAML configuration file.
    """
    global _LOGGING_CONFIGURED
    if _LOGGING_CONFIGURED:
        return

    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            # Ensure log file directory exists before configuring file handlers
            handlers = config.get("handlers", {})
            for handler_cfg in handlers.values():
                if "filename" in handler_cfg:
                    log_file = Path(handler_cfg["filename"])
                    log_file.parent.mkdir(parents=True, exist_ok=True)

            logging.config.dictConfig(config)
            _LOGGING_CONFIGURED = True
            return
        except Exception as exc:
            logging.basicConfig(
                level=logging.INFO,
                format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            )
            logging.warning(
                "Failed to configure logging from %s: %s. Using default basicConfig.",
                config_path,
                exc,
            )
            _LOGGING_CONFIGURED = True
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        _LOGGING_CONFIGURED = True


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Retrieve a configured logger instance.

    Args:
        name: Name of the logger, typically __name__.

    Returns:
        Configured logging.Logger instance.
    """
    if not _LOGGING_CONFIGURED:
        _setup_logging()
    return logging.getLogger(name if name is not None else "smart_route_risk_advisor")
