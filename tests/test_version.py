"""GET /version names the deployed commit (the platform's variable first, then the SHA baked into the image);
GET /health (liveness) answers without a database."""

from importlib.metadata import version

import httpx
import pytest
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider
from httpx import ASGITransport

from marketplace.main.web_entrypoint import create_app


async def _get(path: str) -> httpx.Response:
    app = create_app(container=make_async_container(FastapiProvider()))  # no database providers at all
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api") as client:
        return await client.get(path)


@pytest.mark.parametrize(
    ("render", "baked", "commit"),
    [
        ("abc123", "def456", "abc123"),  # on Render: the deploy's commit
        ("", "def456", "def456"),  # elsewhere: GIT_SHA from `docker build --build-arg GIT_SHA=…`
        ("", "", "unknown"),  # a local run
    ],
)
@pytest.mark.asyncio
async def test_version_names_the_deployed_commit(
    render: str, baked: str, commit: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER_GIT_COMMIT", render)
    monkeypatch.setenv("GIT_SHA", baked)
    response = await _get("/version")
    assert (response.status_code, response.json()) == (200, {"commit": commit, "version": version("marketplace")})


@pytest.mark.asyncio
async def test_liveness_answers_without_a_database() -> None:
    response = await _get("/health")
    assert (response.status_code, response.json()) == (200, {"message": "success"})
