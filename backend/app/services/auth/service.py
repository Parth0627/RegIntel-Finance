"""Account operations: register, login, refresh rotation, logout, profile, password, deletion."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnauthorizedError, ValidationError
from app.models.auth import AuthEvent, OtpChallenge, OtpPurpose, RefreshToken, User, UserRole
from app.models.chat import ChatMessage, ChatSession
from app.models.filings import IngestionRequest
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    SessionDebrief,
)
from app.services.auth import otp, passwords, tokens
from app.services.email.service import OutgoingEmail
from app.services.email.templates import render

logger = logging.getLogger("regintel.auth")

INVALID_CREDENTIALS = "Invalid email or password."
INVALID_CODE = "That code is not valid or has expired. Request a new one."
INVALID_RESET_TOKEN = "This reset link has expired. Start the password reset again."


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _email_or_none(email: str) -> str | None:
    try:
        return normalise_email(email)
    except ValidationError:
        return None


def normalise_email(email: str) -> str:
    try:
        result = validate_email(email.strip(), check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValidationError("Enter a valid email address.", code="INVALID_EMAIL") from exc
    return result.normalized.lower()


@dataclass
class IssuedTokens:
    user: User
    access_token: str
    access_expires_at: datetime
    # None when the cookie should be left as it is (refresh within the grace window)
    refresh_value: str | None


def public_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "email_verified": user.email_verified_at is not None,
        "created_at": as_utc(user.created_at).isoformat() if user.created_at else None,
    }


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    # ------------------------------------------------------------------ helpers
    async def _event(
        self,
        event: str,
        outcome: str,
        user_id: str | None = None,
        ip: str | None = None,
        **detail: Any,
    ) -> None:
        self.session.add(
            AuthEvent(
                user_id=user_id,
                event=event,
                outcome=outcome,
                ip_hash=tokens.hash_ip(ip),
                detail=detail or None,
            )
        )

    async def get_user(self, user_id: str) -> User | None:
        return (
            await self.session.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()

    async def _by_email(self, email: str) -> User | None:
        return (
            await self.session.execute(select(User).where(User.email == email))
        ).scalar_one_or_none()

    async def _issue(
        self, user: User, ip: str | None, user_agent: str | None, family_id: str | None = None
    ) -> tuple[str, datetime, str, RefreshToken]:
        access, expires = tokens.create_access_token(user.id, user.role)
        value = tokens.new_refresh_value()
        row = RefreshToken(
            user_id=user.id,
            token_hash=tokens.hash_refresh_value(value),
            family_id=family_id or str(uuid4()),
            expires_at=utcnow() + timedelta(days=self.settings.REFRESH_TOKEN_DAYS),
            user_agent=(user_agent or "")[:255] or None,
            ip_hash=tokens.hash_ip(ip),
        )
        self.session.add(row)
        return access, expires, value, row

    async def _revoke_all(self, user_id: str) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )

    # ------------------------------------------------------------------ register
    async def register(
        self, email: str, password: str, display_name: str | None, ip: str | None
    ) -> list[OutgoingEmail]:
        """Creates an unverified account and emails a verification code.

        The response never reveals whether the address already has an account: for a verified
        account an "account already exists" email goes out instead of a code, and the same
        bcrypt work is done either way. An unverified account can be claimed again by whoever
        receives the code (its password and name are replaced).
        """
        email = normalise_email(email)
        name = (display_name or "").strip() or None
        if name and len(name) > 100:
            raise ValidationError(
                "Display name must be at most 100 characters.", code="INVALID_DISPLAY_NAME"
            )
        try:
            passwords.check_policy(password, email=email, display_name=name)
        except passwords.PasswordPolicyError as exc:
            raise ValidationError(str(exc), code="WEAK_PASSWORD") from exc
        await otp.check_send_limits(self.session, email, ip)
        password_hash = passwords.hash_password(password)

        existing = await self._by_email(email)
        if existing is not None and existing.email_verified_at is not None:
            await self._event("REGISTER", "EXISTS", user_id=existing.id, ip=ip)
            await self.session.commit()
            return [render("account_exists", email)]

        if existing is None:
            user = User(
                email=email,
                display_name=name,
                password_hash=password_hash,
                role=UserRole.USER,
                email_verified_at=None,
                password_changed_at=utcnow(),
            )
            self.session.add(user)
            await self.session.flush()
        else:
            user = existing
            user.display_name = name
            user.password_hash = password_hash
            user.password_changed_at = utcnow()
        await self._event("REGISTER", "OK", user_id=user.id, ip=ip)
        code = await otp.issue(self.session, user.id, OtpPurpose.SIGNUP_VERIFY, ip)
        return [self._code_email("verify_email", user, code)]

    def _code_email(self, template: str, user: User, code: str) -> OutgoingEmail:
        return render(
            template,
            user.email,
            name=user.display_name or "there",
            code=code,
            minutes=str(self.settings.OTP_TTL_MINUTES),
        )

    # ------------------------------------------------------------------ email codes
    async def verify_email(self, email: str, code: str, ip: str | None) -> None:
        email = _email_or_none(email)
        user = await self._by_email(email) if email else None
        target = user if user is not None and user.email_verified_at is None else None
        challenge = await otp.verify(
            self.session, target.id if target else None, OtpPurpose.SIGNUP_VERIFY, code
        )
        if challenge is None:
            await self._event("VERIFY_EMAIL", "FAILED", user_id=user.id if user else None, ip=ip)
            await self.session.commit()
            raise ValidationError(INVALID_CODE, code="INVALID_CODE")
        target.email_verified_at = utcnow()
        await self._event("VERIFY_EMAIL", "OK", user_id=target.id, ip=ip)
        await self.session.commit()

    async def request_code(self, email: str, purpose: str, ip: str | None) -> list[OutgoingEmail]:
        """Resend or forgot-password. Same response whatever the address; a code goes out only
        when there is an account in the right state (unverified for sign-up, verified for reset).
        """
        if purpose not in OtpPurpose.ALL:
            raise ValidationError("Unknown code purpose.", code="INVALID_PURPOSE")
        email = _email_or_none(email)
        if email is None:
            return []
        await otp.check_send_limits(self.session, email, ip)
        user = await self._by_email(email)
        eligible = user is not None and user.is_active
        if purpose == OtpPurpose.SIGNUP_VERIFY:
            eligible = eligible and user.email_verified_at is None
        else:
            eligible = eligible and user.email_verified_at is not None
        if not eligible:
            await self._event("CODE_REQUEST", "IGNORED", ip=ip, purpose=purpose)
            await self.session.commit()
            return []
        code = await otp.issue(self.session, user.id, purpose, ip)
        await self._event("CODE_REQUEST", "SENT", user_id=user.id, ip=ip, purpose=purpose)
        await self.session.commit()
        template = "verify_email" if purpose == OtpPurpose.SIGNUP_VERIFY else "reset_code"
        return [self._code_email(template, user, code)]

    async def verify_reset_code(
        self, email: str, code: str, ip: str | None
    ) -> tuple[str, datetime]:
        """Exchanges a password-reset code for a one-time reset token (RESET_TOKEN_MINUTES)."""
        email = _email_or_none(email)
        user = await self._by_email(email) if email else None
        target = (
            user
            if user is not None and user.is_active and user.email_verified_at is not None
            else None
        )
        challenge = await otp.verify(
            self.session, target.id if target else None, OtpPurpose.PASSWORD_RESET, code
        )
        if challenge is None:
            await self._event("RESET_VERIFY", "FAILED", user_id=user.id if user else None, ip=ip)
            await self.session.commit()
            raise ValidationError(INVALID_CODE, code="INVALID_CODE")
        token = tokens.new_refresh_value()
        expires = utcnow() + timedelta(minutes=self.settings.RESET_TOKEN_MINUTES)
        challenge.reset_token_hash = tokens.hash_refresh_value(token)
        challenge.reset_expires_at = expires
        await self._event("RESET_VERIFY", "OK", user_id=target.id, ip=ip)
        await self.session.commit()
        return token, expires

    async def reset_password(
        self, reset_token: str, new_password: str, ip: str | None
    ) -> list[OutgoingEmail]:
        now = utcnow()
        challenge = (
            await self.session.execute(
                select(OtpChallenge).where(
                    OtpChallenge.reset_token_hash == tokens.hash_refresh_value(reset_token or ""),
                    OtpChallenge.purpose == OtpPurpose.PASSWORD_RESET,
                )
            )
        ).scalar_one_or_none()
        if (
            challenge is None
            or as_utc(challenge.reset_expires_at) is None
            or as_utc(challenge.reset_expires_at) <= now
        ):
            raise ValidationError(INVALID_RESET_TOKEN, code="INVALID_RESET_TOKEN")
        user = await self.get_user(challenge.user_id)
        if user is None or not user.is_active:
            raise ValidationError(INVALID_RESET_TOKEN, code="INVALID_RESET_TOKEN")
        try:
            passwords.check_policy(new_password, email=user.email, display_name=user.display_name)
        except passwords.PasswordPolicyError as exc:
            # The token stays usable so the user can try a stronger password
            raise ValidationError(str(exc), code="WEAK_PASSWORD") from exc

        user.password_hash = passwords.hash_password(new_password)
        user.password_changed_at = now
        user.failed_login_count = 0
        user.locked_until = None
        await self._revoke_all(user.id)
        challenge.reset_token_hash = None  # single use
        challenge.reset_expires_at = now
        await self._event("PASSWORD_RESET", "OK", user_id=user.id, ip=ip)
        await self.session.commit()
        return [
            render(
                "password_changed",
                user.email,
                name=user.display_name or "there",
                when=now.strftime("%d %b %Y, %H:%M"),
            )
        ]

    # ------------------------------------------------------------------ login
    async def login(
        self, email: str, password: str, ip: str | None, user_agent: str | None
    ) -> IssuedTokens:
        try:
            email = normalise_email(email)
        except ValidationError:
            passwords.burn_equal_time(password)
            raise UnauthorizedError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS") from None
        user = await self._by_email(email)
        if user is None:
            passwords.burn_equal_time(password)
            await self._event("LOGIN", "NO_USER", ip=ip)
            await self.session.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")

        now = utcnow()
        locked_until = as_utc(user.locked_until)
        if locked_until and locked_until > now:
            passwords.burn_equal_time(password)
            await self._event("LOGIN", "LOCKED", user_id=user.id, ip=ip)
            await self.session.commit()
            # Same message as a wrong password, so a lock does not reveal that the account exists
            raise UnauthorizedError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")

        if not passwords.verify_password(password, user.password_hash):
            user.failed_login_count = (user.failed_login_count or 0) + 1
            outcome = "BAD_PASSWORD"
            if user.failed_login_count >= self.settings.LOGIN_MAX_FAILURES:
                user.locked_until = now + timedelta(minutes=self.settings.LOGIN_LOCK_MINUTES)
                user.failed_login_count = 0
                outcome = "LOCKED_NOW"
            await self._event("LOGIN", outcome, user_id=user.id, ip=ip)
            await self.session.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")

        if not user.is_active:
            await self._event("LOGIN", "INACTIVE", user_id=user.id, ip=ip)
            await self.session.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")
        if user.email_verified_at is None:
            await self._event("LOGIN", "UNVERIFIED", user_id=user.id, ip=ip)
            await self.session.commit()
            raise ForbiddenError(
                "Verify your email address before signing in.", code="EMAIL_NOT_VERIFIED"
            )

        user.failed_login_count = 0
        user.locked_until = None
        user.last_login_at = now
        access, expires, value, _ = await self._issue(user, ip, user_agent)
        await self._event("LOGIN", "OK", user_id=user.id, ip=ip)
        await self.session.commit()
        return IssuedTokens(user, access, expires, value)

    # ------------------------------------------------------------------ refresh
    async def refresh(
        self, value: str | None, ip: str | None, user_agent: str | None
    ) -> IssuedTokens:
        if not value:
            raise UnauthorizedError("Sign in required.", code="NO_REFRESH_TOKEN")
        row = (
            await self.session.execute(
                select(RefreshToken).where(
                    RefreshToken.token_hash == tokens.hash_refresh_value(value)
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise UnauthorizedError("Sign in required.", code="INVALID_REFRESH_TOKEN")

        now = utcnow()
        user = await self.get_user(row.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Sign in required.", code="INVALID_REFRESH_TOKEN")

        revoked_at = as_utc(row.revoked_at)
        if revoked_at is not None:
            grace = timedelta(seconds=self.settings.REFRESH_REUSE_GRACE_SECONDS)
            if row.replaced_by and now - revoked_at <= grace:
                # Two tabs refreshed at once: the other tab already rotated this token.
                # Give this tab a new access token and leave the cookie set by the first tab.
                access, expires = tokens.create_access_token(user.id, user.role)
                await self._event("REFRESH", "GRACE", user_id=user.id, ip=ip)
                await self.session.commit()
                return IssuedTokens(user, access, expires, None)
            if row.replaced_by:
                # A rotated token came back after the grace window: treat it as stolen.
                await self.session.execute(
                    update(RefreshToken)
                    .where(
                        RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)
                    )
                    .values(revoked_at=now)
                )
                await self._event("REFRESH", "REUSE_DETECTED", user_id=user.id, ip=ip)
                await self.session.commit()
            raise UnauthorizedError("Sign in required.", code="INVALID_REFRESH_TOKEN")

        if as_utc(row.expires_at) <= now:
            raise UnauthorizedError("Sign in required.", code="REFRESH_TOKEN_EXPIRED")

        access, expires, new_value, new_row = await self._issue(
            user, ip, user_agent, family_id=row.family_id
        )
        await self.session.flush()
        row.revoked_at = now
        row.replaced_by = new_row.id
        await self._event("REFRESH", "OK", user_id=user.id, ip=ip)
        await self.session.commit()
        return IssuedTokens(user, access, expires, new_value)

    # ------------------------------------------------------------------ logout
    async def logout(self, value: str | None, ip: str | None) -> None:
        if not value:
            return
        row = (
            await self.session.execute(
                select(RefreshToken).where(
                    RefreshToken.token_hash == tokens.hash_refresh_value(value)
                )
            )
        ).scalar_one_or_none()
        if row is not None and row.revoked_at is None:
            row.revoked_at = utcnow()
            await self._event("LOGOUT", "OK", user_id=row.user_id, ip=ip)
            await self.session.commit()

    # ------------------------------------------------------------------ profile
    async def require_user(self, user_id: str) -> User:
        user = await self.get_user(user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Sign in required.", code="NOT_AUTHENTICATED")
        return user

    async def update_display_name(self, user_id: str, display_name: str | None) -> User:
        user = await self.require_user(user_id)
        name = (display_name or "").strip() or None
        if name and len(name) > 100:
            raise ValidationError(
                "Display name must be at most 100 characters.", code="INVALID_DISPLAY_NAME"
            )
        user.display_name = name
        await self.session.commit()
        return user

    async def change_password(
        self, user_id: str, current: str, new: str, ip: str | None, user_agent: str | None
    ) -> IssuedTokens:
        user = await self.require_user(user_id)
        if not passwords.verify_password(current, user.password_hash):
            await self._event("PASSWORD_CHANGE", "BAD_PASSWORD", user_id=user.id, ip=ip)
            await self.session.commit()
            raise UnauthorizedError("Current password is incorrect.", code="INVALID_CREDENTIALS")
        try:
            passwords.check_policy(new, email=user.email, display_name=user.display_name)
        except passwords.PasswordPolicyError as exc:
            raise ValidationError(str(exc), code="WEAK_PASSWORD") from exc
        user.password_hash = passwords.hash_password(new)
        user.password_changed_at = utcnow()
        await self._revoke_all(user.id)
        access, expires, value, _ = await self._issue(user, ip, user_agent)
        await self._event("PASSWORD_CHANGE", "OK", user_id=user.id, ip=ip)
        await self.session.commit()
        return IssuedTokens(user, access, expires, value)

    # ------------------------------------------------------------------ deletion
    async def delete_account(self, user_id: str, password: str, ip: str | None) -> dict[str, int]:
        user = await self.require_user(user_id)
        if not passwords.verify_password(password, user.password_hash):
            await self._event("ACCOUNT_DELETE", "BAD_PASSWORD", user_id=user.id, ip=ip)
            await self.session.commit()
            raise UnauthorizedError("Password is incorrect.", code="INVALID_CREDENTIALS")

        return await self.purge_user(user, ip)

    async def purge_user(self, user: User, ip: str | None, **detail: Any) -> dict[str, int]:
        """Deletes an account and every row it owns. Used by self-service deletion (after the
        password check) and by admin deletion (detail records which admin did it)."""
        portfolio_ids = list(
            (
                await self.session.execute(
                    select(Portfolio.portfolio_id).where(Portfolio.owner_user_id == user.id)
                )
            )
            .scalars()
            .all()
        )
        session_ids = list(
            (
                await self.session.execute(
                    select(ChatSession.id).where(ChatSession.owner_user_id == user.id)
                )
            )
            .scalars()
            .all()
        )
        if portfolio_ids:
            # Portfolio rows first: the ledger delete trigger allows ledger rows to go only once
            # their portfolio is gone. Children are then removed explicitly (a no-op where the
            # database already cascaded).
            await self.session.execute(
                delete(Portfolio).where(Portfolio.portfolio_id.in_(portfolio_ids))
            )
            for model in (OrderDecisionSnapshot, Holding, SessionDebrief, LedgerEntry, Order):
                await self.session.execute(
                    delete(model).where(model.portfolio_id.in_(portfolio_ids))
                )
        if session_ids:
            await self.session.execute(
                delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids))
            )
            await self.session.execute(delete(ChatSession).where(ChatSession.id.in_(session_ids)))
        # Sweep: anything else carrying this owner (every per-user table has owner_user_id)
        for model in (OrderDecisionSnapshot, Holding, SessionDebrief, ChatMessage):
            await self.session.execute(delete(model).where(model.owner_user_id == user.id))
        await self.session.execute(delete(ChatSession).where(ChatSession.owner_user_id == user.id))
        # The customer's ingestion requests are their data too
        await self.session.execute(
            delete(IngestionRequest).where(IngestionRequest.requested_by_user_id == user.id)
        )
        await self.session.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        await self.session.execute(delete(OtpChallenge).where(OtpChallenge.user_id == user.id))
        await self.session.execute(
            update(AuthEvent).where(AuthEvent.user_id == user.id).values(user_id=None)
        )
        await self._event("ACCOUNT_DELETE", "OK", ip=ip, **detail)
        await self.session.execute(delete(User).where(User.id == user.id))
        await self.session.commit()
        return {"portfolios": len(portfolio_ids), "chat_sessions": len(session_ids)}
