"""Admin console: user management (ADMIN only). Rules live in services/auth/admin_users.py."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_auth import CurrentAdmin, client_ip, require_admin
from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import ValidationError
from app.db.session import get_db_session
from app.services.auth.admin_users import AdminUserService
from app.services.email.service import send_email

router = APIRouter(prefix="/admin/users", tags=["Admin Users"], dependencies=[Depends(require_admin)])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


class UpdateUserRequest(BaseModel):
    role: Literal["USER", "ADMIN"] | None = None
    is_active: bool | None = None


class DeleteUserRequest(BaseModel):
    confirm_email: str = Field(..., min_length=3, max_length=320)


def _svc(session: AsyncSession, admin: Any) -> AdminUserService:
    return AdminUserService(session, admin.user_id)


@router.get("", response_model=ResponseEnvelope[dict[str, Any]])
async def list_users(
    admin: CurrentAdmin,
    session: DbSession,
    q: str | None = Query(None, max_length=200),
    role: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> ResponseEnvelope[dict[str, Any]]:
    return ok_response(data=await _svc(session, admin).list_users(q, role, status, limit, offset))


@router.get("/{user_id}", response_model=ResponseEnvelope[dict[str, Any]])
async def get_user(user_id: str, admin: CurrentAdmin, session: DbSession) -> ResponseEnvelope[dict[str, Any]]:
    return ok_response(data=await _svc(session, admin).detail(user_id))


@router.patch("/{user_id}", response_model=ResponseEnvelope[dict[str, Any]])
async def update_user(
    user_id: str, body: UpdateUserRequest, admin: CurrentAdmin, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    if body.role is None and body.is_active is None:
        raise ValidationError("Nothing to change: send role or is_active.", code="EMPTY_UPDATE")
    svc = _svc(session, admin)
    data = None
    if body.role is not None:
        data = await svc.set_role(user_id, body.role)
    if body.is_active is not None:
        data = await svc.set_active(user_id, body.is_active)
    return ok_response(data=data)


@router.post("/{user_id}/unlock", response_model=ResponseEnvelope[dict[str, Any]])
async def unlock_user(user_id: str, admin: CurrentAdmin, session: DbSession) -> ResponseEnvelope[dict[str, Any]]:
    return ok_response(data=await _svc(session, admin).unlock(user_id))


@router.post("/{user_id}/sign-out", response_model=ResponseEnvelope[dict[str, Any]])
async def sign_out_user(user_id: str, admin: CurrentAdmin, session: DbSession) -> ResponseEnvelope[dict[str, Any]]:
    return ok_response(data=await _svc(session, admin).sign_out_everywhere(user_id))


@router.post("/{user_id}/verify-email", response_model=ResponseEnvelope[dict[str, Any]])
async def verify_user_email(
    user_id: str, admin: CurrentAdmin, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    return ok_response(data=await _svc(session, admin).mark_verified(user_id))


@router.post("/{user_id}/send-code", response_model=ResponseEnvelope[dict[str, Any]])
async def send_user_code(
    user_id: str, admin: CurrentAdmin, session: DbSession, request: Request, background: BackgroundTasks
) -> ResponseEnvelope[dict[str, Any]]:
    data, messages = await _svc(session, admin).send_verification(user_id, client_ip(request))
    for message in messages:
        background.add_task(send_email, message)
    return ok_response(data=data)


@router.delete("/{user_id}", response_model=ResponseEnvelope[dict[str, Any]])
async def delete_user(
    user_id: str, body: DeleteUserRequest, admin: CurrentAdmin, session: DbSession, request: Request
) -> ResponseEnvelope[dict[str, Any]]:
    removed = await _svc(session, admin).delete(user_id, body.confirm_email, client_ip(request))
    return ok_response(data={"deleted": True, "removed": removed})
