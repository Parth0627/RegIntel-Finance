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

from app.core.config import get_settings
from app.core.errors import ForbiddenError, TooManyRequestsError, UnauthorizedError
from app.db.session import get_db_session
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


def require_admin(principal: Annotated[Principal, Depends(require_user)]) -> Principal:
    if not principal.is_admin:
        raise ForbiddenError("Administrator access required.", code="ADMIN_REQUIRED")
    return principal


CurrentUser = Annotated[Principal, Depends(require_user)]
CurrentAdmin = Annotated[Principal, Depends(require_admin)]
OptionalUser = Annotated[Principal | None, Depends(get_optional_user)]


async def ai_rate_limit(
    request: Request,
    principal: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Principal:
    """Signed-in only, with per-user and per-IP hourly limits (AI summary, chat, Q&A, debrief)."""
    settings = get_settings()
    ok, retry = await rate_limit.hit(
        session, f"ai:user:{principal.user_id}", settings.RATE_AI_PER_USER_PER_HOUR, 3600
    )
    if ok:
        ip_hash = tokens.hash_ip(client_ip(request)) or "unknown"
        ok, retry = await rate_limit.hit(
            session, f"ai:ip:{ip_hash}", settings.RATE_AI_PER_IP_PER_HOUR, 3600
        )
    if not ok:
        raise TooManyRequestsError(retry)
    return principal


AIUser = Annotated[Principal, Depends(ai_rate_limit)]
