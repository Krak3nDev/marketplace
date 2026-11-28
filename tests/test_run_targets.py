"""`make run` / `make run-memory` start the server: uvicorn applies logging.json before the app is imported.

The check needs a fresh interpreter: once anything has imported `marketplace.main.*`, `marketplace.main` is the
package, and a name clash in `marketplace/__init__.py` (a function `main()`) no longer shows. Under
`uvicorn --log-config` nothing has, so `dictConfig` resolved `marketplace.main.log.BusinessProcessFormatter`
through that function and the start failed with "Unable to configure formatter 'colored'".
"""

import contextlib
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Final

import httpx
import pytest

ROOT: Final = Path(__file__).resolve().parents[1]
LOG_CONFIG: Final = ROOT / "src" / "marketplace" / "main" / "logging.json"


# runs `make` in the repository: not in mutation runs, whose copy has no Makefile
pytestmark = pytest.mark.own_db


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def test_logging_json_loads_right_after_import_marketplace() -> None:
    """What `uvicorn --log-config` does first: import the package's parents, then dictConfig the file."""
    script = (
        "import json, logging.config, marketplace\n"
        f"logging.config.dictConfig(json.loads(open({str(LOG_CONFIG)!r}, encoding='utf-8').read()))\n"
        "logging.getLogger('marketplace').info('configured')\n"
    )
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    assert "[bp=-] marketplace:" in result.stderr


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")
def test_make_run_memory_starts_the_server_and_answers() -> None:
    """The very recipe of `make run-memory` (uvicorn --factory --reload --log-config logging.json) on a free port."""
    port = _free_port()
    env = {**os.environ, "NO_COLOR": "1", "PAYMENT_WEBHOOK_SECRET": "run-target-secret"}
    server = subprocess.Popen(
        ["make", "-s", "run-memory", f"PORT={port}"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,  # make, uvicorn's reloader and its worker: one process group, stopped together
    )
    try:
        status = _health(port, server)
    finally:
        _stop_group(server.pid, signal.SIGINT)
        try:
            output, _ = server.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            _stop_group(server.pid, signal.SIGKILL)
            output, _ = server.communicate()
    text = output.decode(errors="replace")
    assert status == 200, text
    assert "Unable to configure" not in text, text
    assert "Application startup complete." in text, text


def _stop_group(group: int, signal_number: int) -> None:
    with contextlib.suppress(ProcessLookupError):  # the start failed: the group is gone already
        os.killpg(group, signal_number)


def _health(port: int, server: subprocess.Popen[bytes]) -> int | None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and server.poll() is None:
        try:
            return httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1).status_code
        except httpx.HTTPError:
            time.sleep(0.3)
    return None
