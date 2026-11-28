"""`marketplace` (the console script, the Docker CMD): uvicorn with the app's own logging config.

uvicorn applies `--log-config` before anything else, so its own lines (startup, access log, errors) go through the
same handler and business-process filter as the app's.
"""

import os
from pathlib import Path
from typing import Final

import uvicorn

__all__ = ["LOGGING_CONFIG", "run"]

LOGGING_CONFIG: Final = Path(__file__).resolve().with_name("logging.json")


def run() -> None:
    uvicorn.run(
        "marketplace.main.web_entrypoint:main",
        factory=True,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_config=str(LOGGING_CONFIG),
    )
