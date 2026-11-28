"""Runs on every commit (lefthook): the app is assembled and every endpoint is routed. No database needed."""

from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.routing import APIRoute

from marketplace.main.web_entrypoint import create_app

EXPECTED_ROUTES = {
    ("GET", "/health"),
    ("GET", "/ready"),
    ("GET", "/version"),
    ("POST", "/users/"),
    ("POST", "/auth/login"),
    ("POST", "/auth/logout"),
    ("POST", "/sellers/"),
    ("PATCH", "/sellers/{seller_id}"),
    ("POST", "/categories/"),
    ("PATCH", "/categories/{category_id}"),
    ("DELETE", "/categories/{category_id}"),
    ("POST", "/products/"),
    ("GET", "/products/"),
    ("PATCH", "/products/{product_id}"),
    ("DELETE", "/products/{product_id}"),
    ("POST", "/orders/checkout"),
    ("POST", "/orders/{order_id}/fulfill"),
    ("POST", "/orders/{order_id}/cancel"),
    ("GET", "/orders/me"),
    ("GET", "/orders/stats/statuses"),
    ("GET", "/orders/stats/daily-revenue"),
    ("POST", "/payments/webhook"),
}


def test_app_assembles_and_routes_every_endpoint() -> None:
    app = create_app(container=make_async_container(FastapiProvider()))
    routed = {(method, route.path) for route in app.routes if isinstance(route, APIRoute) for method in route.methods}
    assert EXPECTED_ROUTES <= routed, sorted(EXPECTED_ROUTES - routed)


def test_every_error_leaves_as_problem_json() -> None:
    app = create_app(container=make_async_container(FastapiProvider()))
    handled = set(app.exception_handlers)
    assert Exception in handled  # anything unexpected -> 500 problem+json, logged
