"""Per-request state the tools read, so the model never passes user ids or image bytes.

The tools act only for the user of the current request: a tool cannot be asked
to read someone else's profile, because it has no user argument to fill in.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass
class RequestContext:
    session_id: str
    email: str | None = None  # None for anonymous users
    image: bytes | None = None
    image_mime: str = "image/jpeg"
    weather: dict | None = None
    tool_log: list[dict] = field(default_factory=list)

    @property
    def identifier(self) -> str:
        """Email for logged-in users, session id for anonymous ones (as v1 did for calendars)."""
        return self.email or self.session_id


_current: ContextVar[RequestContext | None] = ContextVar("skinme_request", default=None)


def set_context(ctx: RequestContext):
    return _current.set(ctx)


def reset_context(token) -> None:
    _current.reset(token)


def current_or_none() -> RequestContext | None:
    return _current.get()


def current() -> RequestContext:
    ctx = _current.get()
    if ctx is None:
        raise RuntimeError("tool called outside a request")
    return ctx
