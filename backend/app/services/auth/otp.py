"""Emailed one-time codes (sign-up verification and password reset).

- 6 digits from the secrets module; only HMAC-SHA256(code, OTP_PEPPER) is stored.
- Expires after OTP_TTL_MINUTES; OTP_MAX_ATTEMPTS wrong tries invalidate it; single use.
- A new code invalidates any earlier active code for the same user and purpose.
- Send limits are keyed by the email address (hashed) and the client IP (hashed) and are checked
  before any account lookup, so they behave the same for addresses with and without an account.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import TooManyRequestsError
from app.models.auth import OtpChallenge, RateLimit
from app.services.auth import rate_limit, tokens


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def code_hmac(code: str) -> str:
    return hmac.new(tokens.otp_pepper(), code.encode("utf-8"), hashlib.sha256).hexdigest()


def email_key(email: str) -> str:
    """Rate-limit key part for an address, without storing the address itself."""
    return hmac.new(tokens.otp_pepper(), email.encode("utf-8"), hashlib.sha256).hexdigest()


async def check_send_limits(session: AsyncSession, email: str, ip: str | None) -> None:
    """Raises TooManyRequestsError (429) when a code may not be sent now.

    Runs for every request, account or not: a 60-second cooldown per address, then hourly
    limits per address and per IP.
    """
    s = get_settings()
    ekey = email_key(email)
    now = _now()

    cooldown_key = f"otp:cooldown:{ekey}"
    row = (
        await session.execute(select(RateLimit).where(RateLimit.key == cooldown_key))
    ).scalar_one_or_none()
    if row is not None:
        elapsed = (now - _as_utc(row.window_start)).total_seconds()
        if elapsed < s.OTP_RESEND_COOLDOWN_SECONDS:
            raise TooManyRequestsError(int(s.OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1)

    ok, retry = await rate_limit.hit(
        session, f"otp:email:{ekey}", s.OTP_SENDS_PER_EMAIL_PER_HOUR, 3600
    )
    if ok:
        ip_hash = tokens.hash_ip(ip) or "unknown"
        ok, retry = await rate_limit.hit(
            session, f"otp:ip:{ip_hash}", s.OTP_SENDS_PER_IP_PER_HOUR, 3600
        )
    if not ok:
        raise TooManyRequestsError(retry)

    # Start the cooldown only for requests that passed every limit
    if row is None:
        session.add(RateLimit(key=cooldown_key, window_start=now, count=1))
    else:
        row.window_start = now
        row.count = 1
    await session.commit()


async def issue(session: AsyncSession, user_id: str, purpose: str, ip: str | None) -> str:
    """Creates a new challenge (invalidating older active ones) and returns the clear code."""
    s = get_settings()
    now = _now()
    await session.execute(
        update(OtpChallenge)
        .where(
            OtpChallenge.user_id == user_id,
            OtpChallenge.purpose == purpose,
            OtpChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    code = new_code()
    session.add(
        OtpChallenge(
            user_id=user_id,
            purpose=purpose,
            code_hmac=code_hmac(code),
            expires_at=now + timedelta(minutes=s.OTP_TTL_MINUTES),
            max_attempts=s.OTP_MAX_ATTEMPTS,
            ip_hash=tokens.hash_ip(ip),
        )
    )
    await session.commit()
    return code


async def verify(
    session: AsyncSession, user_id: str | None, purpose: str, code: str
) -> OtpChallenge | None:
    """Checks a code. Returns the (now consumed) challenge, or None for any failure.

    A wrong code uses one attempt; the last allowed wrong attempt invalidates the challenge.
    Unknown users do the same HMAC work and also return None.
    """
    candidate = code_hmac((code or "").strip())
    if user_id is None:
        hmac.compare_digest(candidate, "0" * 64)
        return None
    now = _now()
    challenge = (
        await session.execute(
            select(OtpChallenge)
            .where(
                OtpChallenge.user_id == user_id,
                OtpChallenge.purpose == purpose,
                OtpChallenge.consumed_at.is_(None),
            )
            .order_by(OtpChallenge.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if challenge is None or _as_utc(challenge.expires_at) <= now:
        hmac.compare_digest(candidate, "0" * 64)
        return None
    if not hmac.compare_digest(candidate, challenge.code_hmac):
        challenge.attempts_used += 1
        if challenge.attempts_used >= challenge.max_attempts:
            challenge.consumed_at = now
        await session.commit()
        return None
    challenge.consumed_at = now
    await session.commit()
    return challenge
