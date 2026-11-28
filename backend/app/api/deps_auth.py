"""Route guards and rate limits.

Every /v1 route declares exactly one access level, and tests/api/test_route_protection.py
reads the route table to enforce it:

- public:          anyone (Depends(public))
- require_user:    any signed-in account (USER or ADMIN)
- require_admin:   ADMIN accounts only

Guards trust the signed access token (user id and role) and do not query the database, so
a deleted account or a role change takes effect within the token's lifetime (15 minutes).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenError, TooManyRequestsError, UnauthorizedError
from app.db.owner_scope import scope_session
from app.db.session import get_db_session, get_sync_db
from app.models.auth import UserRole
from app.services.auth import rate_limit, tokens


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    return None


def _decode(token: str) -> Principal:
    try:
        claims = tokens.decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Your session has expired.", code="TOKEN_EXPIRED") from None
    except jwt.PyJWTError:
        raise UnauthorizedError("Sign in required.", code="INVALID_TOKEN") from None
    if claims.role not in UserRole.ALL:
        raise UnauthorizedError("Sign in required.", code="INVALID_TOKEN")
    return Principal(user_id=claims.user_id, role=claims.role)


def public() -> None:
    """Marks a route as open to everyone."""
    return None


def get_optional_user(request: Request) -> Principal | None:
    """The caller when a valid token is sent; None otherwise (an invalid token is ignored)."""
    token = _bearer(request)
    if not token:
        return None
    try:
        return _decode(token)
    except UnauthorizedError:
        return None


def require_user(request: Request) -> Principal:
    token = _bearer(request)
    if not token:
        raise UnauthorizedError("Sign in required.", code="NOT_AUTHENTICATED")
    return _decode(token)


async def require_admin(
    principal: Annotated[Principal, Depends(require_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Principal:
    """ADMIN only. The token's role is checked first; then (ADMIN_LIVE_ROLE_CHECK, on by default)
    the account itself, so a demoted, disabled or deleted admin loses the console at once instead
    of when the access token expires."""
    if not principal.is_admin:
        raise ForbiddenError("Administrator access required.", code="ADMIN_REQUIRED")
    if get_settings().ADMIN_LIVE_ROLE_CHECK:
        from app.models.auth import User

        user = await session.get(User, principal.user_id)
        if user is None or not user.is_active or user.role != UserRole.ADMIN:
            raise ForbiddenError("Administrator access required.", code="ADMIN_REQUIRED")
    return principal


CurrentUser = Annotated[Principal, Depends(require_user)]
CurrentAdmin = Annotated[Principal, Depends(require_admin)]
OptionalUser = Annotated[Principal | None, Depends(get_optional_user)]


def owned_sync_db(principal: CurrentUser, session: Annotated[Session, Depends(get_sync_db)]) -> Session:
    """The request's database session, limited to the signed-in user's own rows.

    Every ORM query on per-user tables made through this session (by the route or any service
    it calls) filters on owner_user_id inside the query. Routes for per-user data must use it;
    tests/api/test_owner_isolation.py fails for a route that does not.
    """
    return scope_session(session, principal.user_id)


OwnedDb = Annotated[Session, Depends(owned_sync_db)]


def _wait_text(seconds: int) -> str:
    minutes = max(1, -(-int(seconds) // 60))
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


async def ai_rate_limit(
    request: Request,
    principal: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Principal:
    """Signed-in only. Hourly limits stored in the database: per user and per IP across all AI
    features, and one global cap for everyone together (AI_GLOBAL_PER_HOUR)."""
    settings = get_settings()
    ok, retry = await rate_limit.hit(
        session, f"ai:user:{principal.user_id}", settings.RATE_AI_PER_USER_PER_HOUR, 3600
    )
    if not ok:
        raise TooManyRequestsError(
            retry,
            f"You've reached your hourly limit of {settings.RATE_AI_PER_USER_PER_HOUR} AI requests. "
            f"Try again in {_wait_text(retry)}.",
        )
    ip_hash = tokens.hash_ip(client_ip(request)) or "unknown"
    ok, retry = await rate_limit.hit(session, f"ai:ip:{ip_hash}", settings.RATE_AI_PER_IP_PER_HOUR, 3600)
    if not ok:
        raise TooManyRequestsError(
            retry, f"Too many AI requests from this network. Try again in {_wait_text(retry)}."
        )
    ok, retry = await rate_limit.hit(session, "ai:global", settings.AI_GLOBAL_PER_HOUR, 3600)
    if not ok:
        raise TooManyRequestsError(
            retry,
            "The AI features have reached their hourly limit for all users. "
            f"Try again in {_wait_text(retry)}.",
        )
    return principal


def _feature_limit(feature: str, setting: str, label: str):
    """Per-user hourly cap for one AI feature, on top of ai_rate_limit."""

    async def dependency(
        principal: Annotated[Principal, Depends(ai_rate_limit)],
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> Principal:
        limit = int(getattr(get_settings(), setting))
        ok, retry = await rate_limit.hit(session, f"{feature}:user:{principal.user_id}", limit, 3600)
        if not ok:
            raise TooManyRequestsError(
                retry, f"You've used your {limit} {label} this hour. Try again in {_wait_text(retry)}."
            )
        return principal

    dependency.__name__ = f"{feature}_rate_limit"
    return dependency


summary_rate_limit = _feature_limit("summary", "SUMMARY_PER_USER_PER_HOUR", "AI summaries")
chat_rate_limit = _feature_limit("chat", "CHAT_PER_USER_PER_HOUR", "chat messages")
debrief_rate_limit = _feature_limit("debrief", "DEBRIEF_PER_USER_PER_HOUR", "AI debriefs")


AIUser = Annotated[Principal, Depends(ai_rate_limit)]
SummaryUser = Annotated[Principal, Depends(summary_rate_limit)]
ChatUser = Annotated[Principal, Depends(chat_rate_limit)]
DebriefUser = Annotated[Principal, Depends(debrief_rate_limit)]
