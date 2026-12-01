"""E2E: the service runs as it is deployed — a separate uvicorn process, configured only by its environment,
on a PostgreSQL whose schema comes from `alembic upgrade head`. The tests talk to it over real HTTP (TCP, cookies,
raw bytes on the wire); nothing in this process is shared with the server.
"""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
from testcontainers.postgres import PostgresContainer

from tests.db import REPO_ROOT, alembic, ensure_docker_host, postgres_env

WEBHOOK_SECRET = "e2e-webhook-secret"
READY_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class Server:
    base_url: str  # ends in /api, the prefix the app is served under
    webhook_secret: str
    log: Path

    def client(self) -> httpx.Client:
        """A separate cookie jar: one per actor (buyer, seller, provider)."""
        return httpx.Client(base_url=self.base_url, timeout=10.0)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def _wait_until_ready(process: "subprocess.Popen[bytes]", health_url: str, log: Path) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"the server exited with {process.returncode}:\n{log.read_text()[-3000:]}")
        try:
            if httpx.get(health_url, timeout=1.0).status_code == 200:
                return
        except httpx.TransportError:
            pass  # not listening yet
        time.sleep(0.2)
    raise RuntimeError(f"the server was not ready in {READY_TIMEOUT_SECONDS} s:\n{log.read_text()[-3000:]}")


@pytest.fixture(scope="session")
def e2e_database() -> Iterator[dict[str, str]]:
    """A database of its own (nothing left by the integration tests), migrated the way a deployment migrates."""
    ensure_docker_host()
    with PostgresContainer(
        image="postgres:16", username="test", password="test", dbname="marketplace", driver="psycopg"
    ) as pg:
        env = postgres_env(host=pg.get_container_host_ip(), port=int(pg.get_exposed_port(5432)), database="marketplace")
        alembic("upgrade", "head", env=env)
        yield env


@pytest.fixture(scope="session")
def server(e2e_database: dict[str, str], tmp_path_factory: pytest.TempPathFactory) -> Iterator[Server]:
    port = _free_port()
    log = tmp_path_factory.mktemp("e2e") / "server.log"
    # the variables the app reads are set here explicitly: whatever the integration tests put into os.environ
    # (they point at another database) is overridden
    env = {**os.environ, **e2e_database, "PAYMENT_WEBHOOK_SECRET": WEBHOOK_SECRET}
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "marketplace.main.web_entrypoint:main",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    with log.open("wb") as output:
        process = subprocess.Popen(command, env=env, cwd=REPO_ROOT, stdout=output, stderr=subprocess.STDOUT)
        try:
            base_url = f"http://127.0.0.1:{port}/api"
            _wait_until_ready(process, f"{base_url}/health", log)
            yield Server(base_url=base_url, webhook_secret=WEBHOOK_SECRET, log=log)
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
