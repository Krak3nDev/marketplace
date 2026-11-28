"""Shared by the integration and e2e suites: where Docker is, and how a database gets its schema (the migrations)."""

import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Final

__all__ = ["REPO_ROOT", "alembic", "ensure_docker_host", "postgres_env"]

REPO_ROOT: Final = Path(__file__).resolve().parents[1]


def ensure_docker_host() -> None:
    """Pick a reachable docker socket for testcontainers."""
    os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")
    if os.environ.get("DOCKER_HOST"):
        return
    candidates = [
        Path.home() / ".colima/default/docker.sock",  # macOS Colima (default here)
        Path("/var/run/docker.sock"),  # linux / docker desktop
        Path.home() / ".docker/run/docker.sock",  # docker desktop on mac
        Path.home() / ".orbstack/run/docker.sock",  # OrbStack
    ]
    for sock in candidates:
        if sock.exists():
            os.environ["DOCKER_HOST"] = f"unix://{sock}"
            return
    raise RuntimeError(
        "Docker daemon socket not found. Please set DOCKER_HOST explicitly, "
        "e.g. export DOCKER_HOST=unix://$HOME/.colima/default/docker.sock"
    )


def postgres_env(*, host: str, port: int, database: str) -> dict[str, str]:
    """The variables the app and alembic read (DbConfig.from_env); user and password are the test container's."""
    return {
        "POSTGRES_HOST": host,
        "POSTGRES_PORT": str(port),
        "POSTGRES_USER": "test",
        "POSTGRES_PASSWORD": "test",
        "POSTGRES_DB": database,
    }


def alembic(*command: str, env: Mapping[str, str]) -> None:
    """Run alembic the way a deployment does: a separate process, configured only by its environment."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *command],
        env={**os.environ, **env},
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"alembic {' '.join(command)}:\n{result.stdout[-2000:]}{result.stderr[-3000:]}"
