"""FastAPI authentication, CSRF, and RBAC dependencies."""

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import constant_time_equals, derive_csrf_token, sha256_hex, utc_now
from app.infra.email import ConsoleEmailSender, EmailSender
from app.modules.accounts.models import User, UserRole, UserSession
from app.modules.accounts.service import get_role_codes, verify_csrf_token, verify_origin_header


def get_email_sender() -> EmailSender:
    return ConsoleEmailSender()


@dataclass
class AuthContext:
    user: User
    session: UserSession
    raw_session_token: str
    roles: list[str]
    csrf_token: str


def get_current_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AppError(status_code=401, code="UNAUTHENTICATED", message="Authentication required.")

    token_hash = sha256_hex(raw_token)
    session_row = db.scalar(
        select(UserSession).where(UserSession.session_token_hash == token_hash)
    )
    now = utc_now()
    if (
        session_row is None
        or session_row.revoked_at is not None
        or session_row.expires_at <= now
    ):
        raise AppError(
            status_code=401,
            code="SESSION_EXPIRED",
            message="Your session is invalid or has expired. Please sign in again.",
        )

    user = db.scalar(
        select(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .where(User.id == session_row.user_id)
    )
    if user is None or not user.is_active:
        raise AppError(status_code=401, code="UNAUTHENTICATED", message="Account unavailable.")

    csrf_token = derive_csrf_token(raw_token)
    if not constant_time_equals(sha256_hex(csrf_token), session_row.csrf_token_hash):
        raise AppError(status_code=401, code="SESSION_INVALID", message="Session integrity error.")

    return AuthContext(
        user=user,
        session=session_row,
        raw_session_token=raw_token,
        roles=get_role_codes(user),
        csrf_token=csrf_token,
    )


def require_csrf(request: Request, auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
    """Protect state-changing endpoints against CSRF."""
    verify_origin_header(request)
    verify_csrf_token(auth.session, request.headers.get("X-CSRF-Token"))
    return auth


def require_email_verified(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
    if auth.user.email_verified_at is None:
        raise AppError(
            status_code=403,
            code="EMAIL_NOT_VERIFIED",
            message="Verify your email address before continuing.",
        )
    return auth


def require_roles(*allowed_roles: str):
    def _dep(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if not any(role in auth.roles for role in allowed_roles):
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="You do not have permission to access this resource.",
            )
        return auth

    return _dep


def require_approved_recruiter(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
    if "recruiter" not in auth.roles:
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message="Recruiter access required.",
        )
    if auth.user.recruiter_approval_status != "approved":
        raise AppError(
            status_code=403,
            code="RECRUITER_APPROVAL_PENDING",
            message="Your recruiter account must be approved by an administrator first.",
        )
    return auth
