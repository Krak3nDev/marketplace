"""render.yaml stays in step with the code: the health check is the readiness route, deploys wait for CI, and no
secret value is committed. (Read as text: the Blueprint is flat enough, and no YAML parser is a dependency.)"""

import re
from pathlib import Path

from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.routing import APIRoute

from marketplace.main.web_entrypoint import create_app

BLUEPRINT = (Path(__file__).resolve().parents[2] / "render.yaml").read_text(encoding="utf-8")


def _settings(key: str) -> list[str]:
    return re.findall(rf"^\s*-?\s*{key}:\s*([^\s#]+)", BLUEPRINT, flags=re.MULTILINE)


def test_the_health_check_is_the_readiness_route() -> None:
    app = create_app(container=make_async_container(FastapiProvider()))
    routes = {app.root_path + route.path for route in app.routes if isinstance(route, APIRoute)}
    assert _settings("healthCheckPath") == ["/api/ready"]
    assert "/api/ready" in routes


def test_a_commit_is_deployed_only_after_the_checks_pass() -> None:
    assert _settings("autoDeployTrigger") == ["checksPass"]
    # not pinned: the service follows the branch the Blueprint is linked to (main once the stack is merged)
    assert _settings("branch") == []


def test_no_setting_the_free_plan_refuses() -> None:
    assert _settings("maxShutdownDelaySeconds") == []  # Render: "not supported for free tier services"


def test_no_environment_value_is_committed() -> None:
    assert _settings("value") == []  # every variable comes from the database or is entered in the Dashboard
    keys = _settings("key")
    assert keys == ["DATABASE_URL", "PAYMENT_WEBHOOK_SECRET"]
    assert re.search(r"key: PAYMENT_WEBHOOK_SECRET\n\s+generateValue: true", BLUEPRINT)
