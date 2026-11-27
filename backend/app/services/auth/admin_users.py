"""Admin user management: list, inspect and change accounts (admin console Users page).

Safety rules, enforced here (not only in the UI):
- an admin cannot change their own role, disable themselves or delete themselves here;
- the last active ADMIN can never be demoted, disabled or deleted;
- disabling, demoting, deleting or "sign out everywhere" revokes the user's refresh tokens, and
  admin routes re-check the role in the database on every request, so a demoted or disabled admin
  loses the console at once (a customer's existing access token lasts at most 15 minutes).

Every action is written to auth_events against the affected user, with the acting admin in
detail["by"], and shown in that user's activity list.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.auth import AuthEvent, OtpPurpose, RefreshToken, User, UserRole
from app.models.chat import ChatSession
from app.models.portfolio import Portfolio
from app.services.auth.service import AuthService
from app.services.email.service import OutgoingEmail

STATUSES = ("active", "disabled", "unverified", "locked")


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _iso(value: datetime | None) -> str | None:
    value = _as_utc(value)
    return value.isoformat() if value else None


def user_row(user: User, portfolios: int = 0, chats: int = 0) -> dict[str, Any]:
    locked_until = _as_utc(user.locked_until)
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": bool(user.is_active),
        "email_verified": user.email_verified_at is not None,
        "locked": bool(locked_until and locked_until > _now()),
        "failed_login_count": user.failed_login_count or 0,
        "created_at": _iso(user.created_at),
        "last_login_at": _iso(user.last_login_at),
        "portfolio_count": portfolios,
        "chat_count": chats,
    }


class AdminUserService:
    def __init__(self, session: AsyncSession, admin_id: str) -> None:
        self.session = session
        self.admin_id = admin_id
        self.auth = AuthService(session)

    # ------------------------------------------------------------------ reads
    async def list_users(
        self, q: str | None, role: str | None, status: str | None, limit: int, offset: int
    ) -> dict[str, Any]:
        portfolios = (
            select(Portfolio.owner_user_id, func.count().label("n"))
            .where(Portfolio.owner_user_id.is_not(None))
            .group_by(Portfolio.owner_user_id)
            .subquery()
        )
        chats = (
            select(ChatSession.owner_user_id, func.count().label("n"))
            .where(ChatSession.owner_user_id.is_not(None))
            .group_by(ChatSession.owner_user_id)
            .subquery()
        )
        stmt = (
            select(User, func.coalesce(portfolios.c.n, 0), func.coalesce(chats.c.n, 0))
            .outerjoin(portfolios, portfolios.c.owner_user_id == User.id)
            .outerjoin(chats, chats.c.owner_user_id == User.id)
        )
        filters = []
        if q and q.strip():
            like = f"%{q.strip().lower()}%"
            filters.append(or_(func.lower(User.email).like(like), func.lower(User.display_name).like(like)))
        if role:
            if role not in (UserRole.USER, UserRole.ADMIN):
                raise ValidationError("Unknown role.", code="INVALID_ROLE")
            filters.append(User.role == role)
        if status:
            if status not in STATUSES:
                raise ValidationError("Unknown status filter.", code="INVALID_STATUS")
            if status == "active":
                filters.append(User.is_active.is_(True))
            elif status == "disabled":
                filters.append(User.is_active.is_(False))
            elif status == "unverified":
                filters.append(User.email_verified_at.is_(None))
            elif status == "locked":
                filters.append(User.locked_until > _now())
        if filters:
            stmt = stmt.where(*filters)
        total = (
            await self.session.execute(select(func.count()).select_from(User).where(*filters))
        ).scalar_one()
        rows = (
            await self.session.execute(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset))
        ).all()
        summary = {
            "total": (await self.session.execute(select(func.count()).select_from(User))).scalar_one(),
            "admins": (
                await self.session.execute(select(func.count()).select_from(User).where(User.role == UserRole.ADMIN))
            ).scalar_one(),
            "disabled": (
                await self.session.execute(select(func.count()).select_from(User).where(User.is_active.is_(False)))
            ).scalar_one(),
            "unverified": (
                await self.session.execute(
                    select(func.count()).select_from(User).where(User.email_verified_at.is_(None))
                )
            ).scalar_one(),
        }
        return {
            "items": [user_row(u, p, c) for u, p, c in rows],
            "total": total,
            "summary": summary,
        }

    async def _get(self, user_id: str) -> User:
        user = await self.session.get(User, user_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")
        return user

    async def detail(self, user_id: str) -> dict[str, Any]:
        user = await self._get(user_id)
        portfolios = (
            await self.session.execute(
                select(func.count()).select_from(Portfolio).where(Portfolio.owner_user_id == user.id)
            )
        ).scalar_one()
        chats = (
            await self.session.execute(
                select(func.count()).select_from(ChatSession).where(ChatSession.owner_user_id == user.id)
            )
        ).scalar_one()
        sessions = (
            await self.session.execute(
                select(func.count())
                .select_from(RefreshToken)
                .where(
                    RefreshToken.user_id == user.id,
                    RefreshToken.revoked_at.is_(None),
                    RefreshToken.expires_at > _now(),
                )
            )
        ).scalar_one()
        events = (
            await self.session.execute(
                select(AuthEvent)
                .where(AuthEvent.user_id == user.id)
                .order_by(AuthEvent.created_at.desc())
                .limit(25)
            )
        ).scalars()
        admin_emails: dict[str, str] = {}
        activity = []
        for e in events:
            by = (e.detail or {}).get("by")
            if by and by not in admin_emails:
                actor = await self.session.get(User, by)
                admin_emails[by] = actor.email if actor else "a deleted admin"
            activity.append(
                {
                    "event": e.event,
                    "outcome": e.outcome,
                    "at": _iso(e.created_at),
                    "by": admin_emails.get(by) if by else None,
                    "change": (e.detail or {}).get("change"),
                }
            )
        return {**user_row(user, portfolios, chats), "active_sessions": sessions, "activity": activity}

    # ------------------------------------------------------------------ guards
    async def _active_admins_other_than(self, user_id: str) -> int:
        return (
            await self.session.execute(
                select(func.count())
                .select_from(User)
                .where(User.role == UserRole.ADMIN, User.is_active.is_(True), User.id != user_id)
            )
        ).scalar_one()

    def _not_self(self, user: User, what: str) -> None:
        if user.id == self.admin_id:
            raise ConflictError(f"You can't {what} your own account here.", code="SELF_ACTION")

    async def _keep_an_admin(self, user: User, what: str) -> None:
        if user.role == UserRole.ADMIN and user.is_active and await self._active_admins_other_than(user.id) == 0:
            raise ConflictError(
                f"You can't {what} the last active administrator. Make another account an admin first.",
                code="LAST_ADMIN",
            )

    async def _log(self, user: User, event: str, change: str) -> None:
        await self.auth._event(event, "OK", user_id=user.id, by=self.admin_id, change=change)

    async def _revoke(self, user: User) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_now())
        )

    # ------------------------------------------------------------------ actions
    async def set_role(self, user_id: str, role: str) -> dict[str, Any]:
        if role not in (UserRole.USER, UserRole.ADMIN):
            raise ValidationError("Role must be USER or ADMIN.", code="INVALID_ROLE")
        user = await self._get(user_id)
        if user.role == role:
            return await self.detail(user.id)
        self._not_self(user, "change the role of")
        if role == UserRole.USER:
            await self._keep_an_admin(user, "demote")
        before = user.role
        user.role = role
        await self._revoke(user)  # new tokens carry the new role
        await self._log(user, "ADMIN_ROLE_CHANGE", f"{before} -> {role}")
        await self.session.commit()
        return await self.detail(user.id)

    async def set_active(self, user_id: str, active: bool) -> dict[str, Any]:
        user = await self._get(user_id)
        if bool(user.is_active) == active:
            return await self.detail(user.id)
        if not active:
            self._not_self(user, "disable")
            await self._keep_an_admin(user, "disable")
            await self._revoke(user)
        user.is_active = active
        await self._log(user, "ADMIN_ENABLE" if active else "ADMIN_DISABLE", "enabled" if active else "disabled")
        await self.session.commit()
        return await self.detail(user.id)

    async def unlock(self, user_id: str) -> dict[str, Any]:
        user = await self._get(user_id)
        user.failed_login_count = 0
        user.locked_until = None
        await self._log(user, "ADMIN_UNLOCK", "sign-in lock cleared")
        await self.session.commit()
        return await self.detail(user.id)

    async def sign_out_everywhere(self, user_id: str) -> dict[str, Any]:
        user = await self._get(user_id)
        await self._revoke(user)
        await self._log(user, "ADMIN_SIGN_OUT", "all sessions ended")
        await self.session.commit()
        return await self.detail(user.id)

    async def mark_verified(self, user_id: str) -> dict[str, Any]:
        user = await self._get(user_id)
        if user.email_verified_at is None:
            user.email_verified_at = _now()
            await self._log(user, "ADMIN_VERIFY_EMAIL", "email marked as verified")
            await self.session.commit()
        return await self.detail(user.id)

    async def send_verification(self, user_id: str, ip: str | None) -> tuple[dict[str, Any], list[OutgoingEmail]]:
        user = await self._get(user_id)
        if user.email_verified_at is not None:
            raise ConflictError("This email address is already verified.", code="ALREADY_VERIFIED")
        messages = await self.auth.request_code(user.email, OtpPurpose.SIGNUP_VERIFY, ip)
        await self._log(user, "ADMIN_SEND_CODE", "verification code sent")
        await self.session.commit()
        return await self.detail(user.id), messages

    async def delete(self, user_id: str, confirm_email: str, ip: str | None) -> dict[str, int]:
        user = await self._get(user_id)
        self._not_self(user, "delete")
        await self._keep_an_admin(user, "delete")
        if (confirm_email or "").strip().lower() != user.email.lower():
            raise ValidationError("Type the user's email address exactly to confirm.", code="CONFIRMATION_MISMATCH")
        return await self.auth.purge_user(user, ip, by=self.admin_id, change="account deleted by an admin")
