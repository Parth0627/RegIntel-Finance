"""Authentication endpoints: register, login, refresh, logout, me, password, account deletion.

The refresh token lives only in an httpOnly cookie scoped to /v1/auth. Refresh and logout
also require the X-Requested-With header, which a cross-site form cannot send.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps_auth import CurrentUser, client_ip, public
from app.core.config import get_settings
from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import ForbiddenError, TooManyRequestsError
from app.db.session import get_db_session
from app.models.auth import OtpPurpose
from app.services.auth import rate_limit, tokens
from app.services.auth.service import AuthService, IssuedTokens, public_user
from app.services.email.service import OutgoingEmail, send_email

router = APIRouter(prefix="/auth", tags=["Auth"])

REFRESH_COOKIE = "regintel_refresh"
COOKIE_PATH = "/v1/auth"
CSRF_HEADER = "x-requested-with"

DbSession = Annotated[AsyncSession, Depends(get_db_session)]


class RegisterRequest(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)
    display_name: str | None = Field(default=None, max_length=100)


class EmailCodeRequest(BaseModel):
    email: str = Field(max_length=320)
    code: str = Field(max_length=12)


class ResendCodeRequest(BaseModel):
    email: str = Field(max_length=320)
    purpose: str = Field(default=OtpPurpose.SIGNUP_VERIFY, max_length=20)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(max_length=320)


class ResetPasswordRequest(BaseModel):
    reset_token: str = Field(max_length=128)
    new_password: str = Field(max_length=256)


class LoginRequest(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)


class UpdateMeRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=100)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class DeleteAccountRequest(BaseModel):
    password: str = Field(max_length=256)


def _secure_cookie(request: Request) -> bool:
    configured = get_settings().AUTH_COOKIE_SECURE
    if configured is not None:
        return configured
    return (request.url.hostname or "") not in ("localhost", "127.0.0.1", "testserver")


def _set_refresh_cookie(request: Request, response: Response, value: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        value,
        max_age=get_settings().REFRESH_TOKEN_DAYS * 86400,
        httponly=True,
        secure=_secure_cookie(request),
        samesite="lax",
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        REFRESH_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=_secure_cookie(request),
        samesite="lax",
    )


def _require_csrf_header(request: Request) -> None:
    if not request.headers.get(CSRF_HEADER):
        raise ForbiddenError("Missing X-Requested-With header.", code="CSRF_HEADER_REQUIRED")


def _token_payload(issued: IssuedTokens) -> dict[str, Any]:
    return {
        "access_token": issued.access_token,
        "token_type": "bearer",
        "expires_at": issued.access_expires_at.isoformat(),
        "user": public_user(issued.user),
    }


async def _limit(session: AsyncSession, key: str, limit: int, window: int) -> None:
    ok, retry = await rate_limit.hit(session, key, limit, window)
    if not ok:
        raise TooManyRequestsError(retry)


# Same wording whether or not the address has an account
CODE_SENT_MESSAGE = (
    "If that address can receive email, a code is on its way. It expires in {minutes} minutes."
)


def _queue(background: BackgroundTasks, messages: list[OutgoingEmail]) -> None:
    """Emails go out after the response, so the request never waits for the mail server."""
    for message in messages:
        background.add_task(send_email, message)


def _code_sent() -> dict[str, Any]:
    minutes = get_settings().OTP_TTL_MINUTES
    return {"message": CODE_SENT_MESSAGE.format(minutes=minutes), "expires_in_minutes": minutes}


@router.post(
    "/register",
    response_model=ResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(public)],
)
async def register(
    body: RegisterRequest, request: Request, background: BackgroundTasks, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    ip = client_ip(request)
    await _limit(
        session,
        f"register:ip:{tokens.hash_ip(ip)}",
        get_settings().RATE_REGISTER_PER_IP_PER_HOUR,
        3600,
    )
    messages = await AuthService(session).register(body.email, body.password, body.display_name, ip)
    _queue(background, messages)
    return ok_response(data={**_code_sent(), "verification_required": True})


@router.post(
    "/verify-email", response_model=ResponseEnvelope[dict[str, Any]], dependencies=[Depends(public)]
)
async def verify_email(
    body: EmailCodeRequest, request: Request, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    await AuthService(session).verify_email(body.email, body.code, client_ip(request))
    return ok_response(data={"verified": True})


@router.post(
    "/resend-code",
    response_model=ResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(public)],
)
async def resend_code(
    body: ResendCodeRequest, request: Request, background: BackgroundTasks, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    messages = await AuthService(session).request_code(body.email, body.purpose, client_ip(request))
    _queue(background, messages)
    return ok_response(data=_code_sent())


@router.post(
    "/forgot-password",
    response_model=ResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(public)],
)
async def forgot_password(
    body: ForgotPasswordRequest, request: Request, background: BackgroundTasks, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    messages = await AuthService(session).request_code(
        body.email, OtpPurpose.PASSWORD_RESET, client_ip(request)
    )
    _queue(background, messages)
    return ok_response(data=_code_sent())


@router.post(
    "/reset-password/verify",
    response_model=ResponseEnvelope[dict[str, Any]],
    dependencies=[Depends(public)],
)
async def verify_reset_code(
    body: EmailCodeRequest, request: Request, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    token, expires = await AuthService(session).verify_reset_code(
        body.email, body.code, client_ip(request)
    )
    return ok_response(data={"reset_token": token, "expires_at": expires.isoformat()})


@router.post(
    "/reset-password",
    response_model=ResponseEnvelope[dict[str, Any]],
    dependencies=[Depends(public)],
)
async def reset_password(
    body: ResetPasswordRequest, request: Request, background: BackgroundTasks, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    messages = await AuthService(session).reset_password(
        body.reset_token, body.new_password, client_ip(request)
    )
    _queue(background, messages)
    return ok_response(data={"password_reset": True, "signed_out_everywhere": True})


@router.post(
    "/login", response_model=ResponseEnvelope[dict[str, Any]], dependencies=[Depends(public)]
)
async def login(
    body: LoginRequest, request: Request, response: Response, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    ip = client_ip(request)
    await _limit(
        session, f"login:ip:{tokens.hash_ip(ip)}", get_settings().RATE_LOGIN_PER_IP_PER_MIN, 60
    )
    issued = await AuthService(session).login(
        body.email, body.password, ip, request.headers.get("user-agent")
    )
    _set_refresh_cookie(request, response, issued.refresh_value or "")
    return ok_response(data=_token_payload(issued))


@router.post(
    "/refresh", response_model=ResponseEnvelope[dict[str, Any]], dependencies=[Depends(public)]
)
async def refresh(
    request: Request, response: Response, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    _require_csrf_header(request)
    issued = await AuthService(session).refresh(
        request.cookies.get(REFRESH_COOKIE), client_ip(request), request.headers.get("user-agent")
    )
    if issued.refresh_value:
        _set_refresh_cookie(request, response, issued.refresh_value)
    return ok_response(data=_token_payload(issued))


@router.post(
    "/logout", response_model=ResponseEnvelope[dict[str, Any]], dependencies=[Depends(public)]
)
async def logout(
    request: Request, response: Response, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    _require_csrf_header(request)
    await AuthService(session).logout(request.cookies.get(REFRESH_COOKIE), client_ip(request))
    _clear_refresh_cookie(request, response)
    return ok_response(data={"signed_out": True})


@router.get("/me", response_model=ResponseEnvelope[dict[str, Any]])
async def me(principal: CurrentUser, session: DbSession) -> ResponseEnvelope[dict[str, Any]]:
    user = await AuthService(session).require_user(principal.user_id)
    return ok_response(data={"user": public_user(user)})


@router.patch("/me", response_model=ResponseEnvelope[dict[str, Any]])
async def update_me(
    body: UpdateMeRequest, principal: CurrentUser, session: DbSession
) -> ResponseEnvelope[dict[str, Any]]:
    user = await AuthService(session).update_display_name(principal.user_id, body.display_name)
    return ok_response(data={"user": public_user(user)})


@router.post("/change-password", response_model=ResponseEnvelope[dict[str, Any]])
async def change_password(
    body: ChangePasswordRequest,
    principal: CurrentUser,
    request: Request,
    response: Response,
    session: DbSession,
) -> ResponseEnvelope[dict[str, Any]]:
    issued = await AuthService(session).change_password(
        principal.user_id,
        body.current_password,
        body.new_password,
        client_ip(request),
        request.headers.get("user-agent"),
    )
    _set_refresh_cookie(request, response, issued.refresh_value or "")
    return ok_response(data=_token_payload(issued))


@router.delete("/me", response_model=ResponseEnvelope[dict[str, Any]])
async def delete_me(
    body: DeleteAccountRequest,
    principal: CurrentUser,
    request: Request,
    response: Response,
    session: DbSession,
) -> ResponseEnvelope[dict[str, Any]]:
    removed = await AuthService(session).delete_account(
        principal.user_id, body.password, client_ip(request)
    )
    _clear_refresh_cookie(request, response)
    return ok_response(data={"deleted": True, "removed": removed})
