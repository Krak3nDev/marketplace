import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

__all__ = ["SESSION_TTL", "ActiveSession", "ExpiredSession", "RevokedSession", "Session", "SessionState"]

SESSION_TTL: Final = timedelta(hours=2)


@dataclass(frozen=True, kw_only=True)
class ActiveSession:
    user_id: int
    expires_at: datetime


@dataclass(frozen=True, kw_only=True)
class RevokedSession:
    revoked_at: datetime


@dataclass(frozen=True, kw_only=True)
class ExpiredSession:
    expired_at: datetime


type SessionState = ActiveSession | RevokedSession | ExpiredSession


@dataclass
class Session:
    """The stored row. Whether it is usable depends on the clock, so the state is derived, never stored."""

    session_id: str
    user_id: int
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
    user_agent: str | None = None
    ip_address: str | None = None

    @classmethod
    def open(
        cls, *, user_id: int, now: datetime, user_agent: str | None = None, ip_address: str | None = None
    ) -> "Session":
        return cls(
            session_id=str(uuid.uuid4()),
            user_id=user_id,
            created_at=now,
            expires_at=now + SESSION_TTL,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    def state(self, *, now: datetime) -> SessionState:
        if self.revoked_at is not None:
            return RevokedSession(revoked_at=self.revoked_at)
        if self.expires_at <= now:
            return ExpiredSession(expired_at=self.expires_at)
        return ActiveSession(user_id=self.user_id, expires_at=self.expires_at)

    def extend(self, *, now: datetime) -> None:
        """Sliding expiry: a used session lives SESSION_TTL from its last use (not a growing TTL)."""
        self.expires_at = now + SESSION_TTL

    def revoke(self, *, now: datetime) -> None:
        self.revoked_at = now
