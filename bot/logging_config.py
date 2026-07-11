"""
Logging configuration for the Binance Futures trading bot.

Sets up a dual-handler logger:
- Console handler : INFO level, concise single-line format
- Rotating file handler : DEBUG level, detailed format with timestamp/module/level
                          stored under ``logs/trading_bot.log``

Usage
-----
    from bot.logging_config import get_logger
    logger = get_logger(__name__)
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_FILE = _LOG_DIR / "trading_bot.log"
_MAX_BYTES = 5 * 1024 * 1024   # 5 MB per file
_BACKUP_COUNT = 5               # keep up to 5 rotated files

_CONSOLE_FORMAT = "%(levelname)-8s | %(message)s"
_FILE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s"
_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"

_ROOT_LOGGER_NAME = "trading_bot"
_configured: bool = False   # guard against double-configuration


def configure_logging() -> None:
    """
    Configure the root ``trading_bot`` logger with console + rotating file handlers.

    This function is idempotent — calling it more than once has no effect.
    Call this once at application startup (in ``cli.py``) before any logging occurs.
    """
    global _configured
    if _configured:
        return

    # Ensure the logs directory exists
    _LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger(_ROOT_LOGGER_NAME)
    root.setLevel(logging.DEBUG)   # capture everything; handlers filter individually

    # ---- Console handler (INFO+) ----------------------------------------
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter(fmt=_CONSOLE_FORMAT)
    )

    # ---- Rotating file handler (DEBUG+) ------------------------------------
    file_handler = RotatingFileHandler(
        filename=str(_LOG_FILE),
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(fmt=_FILE_FORMAT, datefmt=_DATE_FORMAT)
    )

    root.addHandler(console_handler)
    root.addHandler(file_handler)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    """
    Return a child logger of the ``trading_bot`` root logger.

    Parameters
    ----------
    name : str
        Typically ``__name__`` of the calling module.  If the name does not
        already start with the root logger name, it is prefixed automatically
        so all bot loggers share the same handler chain.

    Returns
    -------
    logging.Logger
    """
    if not name.startswith(_ROOT_LOGGER_NAME):
        name = f"{_ROOT_LOGGER_NAME}.{name}"
    return logging.getLogger(name)
