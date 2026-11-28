"""The business-process id of the current request: set once by CorrelationIdMiddleware, read by the log filter."""

from typing import Final

from asgi_correlation_id import correlation_id

__all__ = ["BUSINESS_PROCESS_HEADER", "business_process_headers"]

BUSINESS_PROCESS_HEADER: Final = "X-Business-Process-Id"


def business_process_headers() -> dict[str, str]:
    """The id as a response header, for responses sent outside the middleware (the 500 handler)."""
    process_id = correlation_id.get()
    return {BUSINESS_PROCESS_HEADER: process_id} if process_id else {}
