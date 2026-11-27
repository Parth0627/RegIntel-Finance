"""Access tokens (JWT, HS256) and refresh-token values.

Access token claims: sub (user id), role, iat, exp, jti, typ="access".
Refresh tokens are opaque 256-bit random values; only their SHA-256 digest is stored.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import uuid4

import jwt

from app.core.config import get_settings

logger = logging.getLogger("regintel.auth")

ALGORITHM = "HS256"
MIN_SECRET_BYTES = 32


class AuthConfigError(RuntimeError):
    """The auth configuration is unsafe for this environment."""


@lru_cache(maxsize=1)
def _dev_fallback_secret() -> str:
    logger.warning(
        "JWT_SECRET is not set; using a temporary random secret (development only). "
        "Sign-ins end when the API restarts."
    )
    return secrets.token_urlsafe(48)


def jwt_secret() -> str:
    settings = get_settings()
    secret = settings.JWT_SECRET
    if secret and len(secret.encode("utf-8")) >= MIN_SECRET_BYTES:
        return secret
    if settings.ENVIRONMENT == "development":
        if secret:
            logger.warning(
                "JWT_SECRET is shorter than %d bytes; using a temporary secret.", MIN_SECRET_BYTES
            )
        return _dev_fallback_secret()
    raise AuthConfigError(
        f"JWT_SECRET must be set to at least {MIN_SECRET_BYTES} bytes when ENVIRONMENT is "
        f"'{settings.ENVIRONMENT}'."
    )


def ensure_auth_config() -> None:
    """Called at startup: refuses to start outside development without a strong JWT_SECRET."""
    jwt_secret()


def _pepper() -> bytes:
    pepper = get_settings().OTP_PEPPER
    return (pepper or jwt_secret()).encode("utf-8")


def hash_ip(ip: str | None) -> str | None:
    if not ip:
        return None
    return hmac.new(_pepper(), ip.encode("utf-8"), hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class AccessClaims:
    user_id: str
    role: str
    issued_at: datetime
    expires_at: datetime
    jti: str


def create_access_token(
    user_id: str, role: str, now: datetime | None = None
) -> tuple[str, datetime]:
    now = now or datetime.now(UTC)
    expires = now + timedelta(minutes=get_settings().ACCESS_TOKEN_MINUTES)
    payload = {
        "sub": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": str(uuid4()),
        "typ": "access",
    }
    return jwt.encode(payload, jwt_secret(), algorithm=ALGORITHM), expires


def decode_access_token(token: str) -> AccessClaims:
    """Raises jwt.PyJWTError for any invalid, forged or expired token."""
    data = jwt.decode(
        token,
        jwt_secret(),
        algorithms=[ALGORITHM],
        options={"require": ["sub", "role", "iat", "exp", "jti"]},
    )
    if data.get("typ") != "access":
        raise jwt.InvalidTokenError("Not an access token")
    return AccessClaims(
        user_id=str(data["sub"]),
        role=str(data["role"]),
        issued_at=datetime.fromtimestamp(int(data["iat"]), tz=UTC),
        expires_at=datetime.fromtimestamp(int(data["exp"]), tz=UTC),
        jti=str(data["jti"]),
    )


def new_refresh_value() -> str:
    """256 bits of randomness, URL-safe."""
    return secrets.token_urlsafe(32)


def hash_refresh_value(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
