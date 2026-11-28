from typing import Protocol

__all__ = ["SessionIdSource"]


class SessionIdSource(Protocol):
    """Where the current request's session id comes from (the web layer reads it from a cookie)."""

    def get(self) -> str | None: ...
