from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import UnauthenticatedException

__all__ = ["UnauthorizedError"]


class UnauthorizedError(UnauthenticatedException):
    """No valid session: the global handler answers 401 (it used to fall through to 500)."""

    def __init__(self, message: str = "Sign in to continue") -> None:
        super().__init__(code=ErrorCode.APP_AUTH_REQUIRED, message=message)
