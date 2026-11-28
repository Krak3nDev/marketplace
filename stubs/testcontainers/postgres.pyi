# Minimal hand-written stub: testcontainers ships no type hints, and an untyped
# import would leak Any into the tests (mypy: disallow_any_unimported).
from types import TracebackType
from typing import Protocol, Self

class _DockerContainer(Protocol):
    def stop(self) -> None: ...

class PostgresContainer:
    def __init__(
        self,
        image: str = ...,
        port: int = ...,
        username: str | None = ...,
        password: str | None = ...,
        dbname: str | None = ...,
        driver: str | None = ...,
    ) -> None: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def get_container_host_ip(self) -> str: ...
    def get_exposed_port(self, port: int) -> int: ...
    def get_connection_url(self, host: str | None = ..., driver: str | None = ...) -> str: ...
    def get_wrapped_container(self) -> _DockerContainer: ...
