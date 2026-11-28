"""Read what the shipped logging config writes (create_app() re-applies it, dropping pytest's caplog handler)."""

import io
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

from marketplace.main.log import setup_logging

__all__ = ["formatted_lines", "shipped_log_output"]

ANSI: Final = re.compile(r"\x1b\[[0-9;]*m")


@contextmanager
def shipped_log_output() -> Iterator[io.StringIO]:
    """Configure logging from the shipped logging.json and capture what its console handler writes."""
    setup_logging()
    console = next(handler for handler in logging.getLogger().handlers if handler.name == "console")
    assert isinstance(console, logging.StreamHandler)
    output = io.StringIO()
    previous = console.setStream(output)
    try:
        yield output
    finally:
        console.setStream(previous)


def formatted_lines(output: io.StringIO) -> list[str]:
    """The physical lines written, without colorlog's colour codes."""
    return [ANSI.sub("", line) for line in output.getvalue().splitlines() if line.strip()]
