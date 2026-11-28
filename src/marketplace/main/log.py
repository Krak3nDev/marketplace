import json
import logging
from logging.config import dictConfig
from pathlib import Path

import colorlog

__all__ = ["BusinessProcessFormatter", "parse_logging_config", "setup_logging"]


class BusinessProcessFormatter(colorlog.ColoredFormatter):
    """Every physical line of a record carries its business-process id, not only the first one.

    A multi-line record (a traceback that uvicorn logs when the start-up fails, any message with a newline) goes on
    with `[bp=<id>] | ` instead of bare lines, so grepping one id finds every line of it.
    """

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        if "\n" not in text:
            return text
        first, *rest = text.split("\n")
        tag = f"[bp={getattr(record, 'correlation_id', '-')}] | "
        return "\n".join([first, *(f"{tag}{line}" for line in rest)])


def parse_logging_config(path: str | Path | None = None) -> dict[str, object]:
    if path is None:
        current_dir = Path(__file__).resolve().parent
        config_path = current_dir / "logging.json"
    else:
        config_path = Path(path).resolve()

    with config_path.open("r", encoding="utf-8") as f:
        config: dict[str, object] = json.load(f)
    return config


def setup_logging() -> None:
    config = parse_logging_config()
    dictConfig(config)


if __name__ == "__main__":
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    logger.critical("Critical message")
