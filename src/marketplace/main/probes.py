"""Deploy probes: /ready (the platform's health check) and /version (which commit is deployed).

They live in main/, the composition root: readiness probes the database and the migrations (infrastructure), which
presentation may not import (architecture rule 9). Liveness is GET /health (presentation/web/root.py): the process
answers, nothing else is checked, so a slow database does not get a healthy process restarted.
"""

import os
from importlib.metadata import version
from typing import Final, assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, status
from fastapi.responses import ORJSONResponse
from sqlalchemy.ext.asyncio import AsyncEngine

from marketplace.infrastructure.persistence.operations.schema import Ahead, AtHead, Behind, Unreachable, schema_state

__all__ = ["probe_router"]

probe_router = APIRouter(tags=["probes"], route_class=DishkaRoute)

# Render sets RENDER_GIT_COMMIT for the deploy; GIT_SHA is baked into the image at build time (Dockerfile ARG)
COMMIT_VARIABLES: Final = ("RENDER_GIT_COMMIT", "GIT_SHA")


@probe_router.get("/ready")
async def ready(engine: FromDishka[AsyncEngine]) -> ORJSONResponse:
    """200 once the database answers and has this version's migrations; until then 503 and no traffic."""
    state = await schema_state(engine)
    match state:
        case AtHead(revision=revision):
            return ORJSONResponse({"status": "ready", "schema": revision})
        case Ahead(current=current):  # a newer version has migrated: keep serving until it takes over
            return ORJSONResponse({"status": "ready", "schema": list(current), "note": "database is ahead"})
        case Behind(current=current, head=head):
            return ORJSONResponse(
                {"status": "migrations pending", "schema": list(current), "head": head},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        case Unreachable(error=error):
            return ORJSONResponse(
                {"status": "database unreachable", "error": error},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        case _:
            assert_never(state)


@probe_router.get("/version")
async def deployed_version() -> dict[str, str]:
    commit = next((sha for name in COMMIT_VARIABLES if (sha := os.environ.get(name, "").strip())), "unknown")
    return {"commit": commit, "version": version("marketplace")}
