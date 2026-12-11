from typing import Annotated

from fastapi import Depends, Request
from supabase import AsyncClient
from supabase_auth.errors import AuthApiError

from .errors import AppError, log
from .schemas.common import Principal, Role


def service_db(request: Request) -> AsyncClient:
    if not hasattr(request.app.state, "db"):
        raise AppError("internal_error", "The server configuration is incomplete.", 503)
    return request.app.state.db


Db = Annotated[AsyncClient, Depends(service_db)]


async def get_current_user(request: Request, db: Db) -> Principal:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    unauthorized = {"WWW-Authenticate": "Bearer"}
    if scheme.lower() != "bearer" or not token.strip():
        raise AppError("missing_token", "Sign in to continue.", 401, unauthorized)
    try:
        response = await request.app.state.auth.auth.get_user(token.strip())
    except AuthApiError as exc:
        code = getattr(exc, "code", None)
        status = getattr(exc, "status", 0)
        if status not in (400, 401, 403):
            log("auth_unavailable", upstream_status=status)
            raise AppError("internal_error", "Sign-in verification is temporarily unavailable.", 503) from None
        expired = code in {"session_expired", "token_expired"} or "expired" in str(exc).lower()
        log("auth_denied", reason="expired" if expired else "invalid", upstream_status=status)
        raise AppError("expired_token" if expired else "invalid_token", "Sign in again.", 401, unauthorized) from None
    user = response.user if response else None
    if not user:
        raise AppError("invalid_token", "Sign in again.", 401, unauthorized)
    result = await db.table("profiles").select("id,email,role").eq("id", str(user.id)).limit(1).execute()
    if not result.data:
        log("profile_missing")
        raise AppError("forbidden", "Your account does not have workspace access.", 403)
    return Principal.model_validate(result.data[0])


CurrentUser = Annotated[Principal, Depends(get_current_user)]


def require_role(role: Role):
    async def check(user: CurrentUser):
        if user.role != role:
            raise AppError("forbidden", "You do not have permission for this action.", 403)
        return user

    return check
