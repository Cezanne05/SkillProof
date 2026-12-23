"""Auth, profile, wallet, and recruiter-gate API endpoints."""

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.rate_limit import (
    AUTH_FORGOT_PASSWORD_LIMIT,
    AUTH_LOGIN_LIMIT,
    AUTH_REGISTER_LIMIT,
    AUTH_RESEND_VERIFY_LIMIT,
    AUTH_RESET_PASSWORD_LIMIT,
    enforce_rate_limit,
)
from app.infra.email import EmailSender
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    get_email_sender,
    require_approved_recruiter,
    require_csrf,
)
from app.modules.accounts.schemas import (
    EmailOnlyRequest,
    GenericMessageResponse,
    LedgerItemResponse,
    LedgerPageResponse,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenRequest,
    UserSummaryResponse,
    WalletSummary,
)
from app.modules.accounts.service import (
    build_profile_response,
    build_user_summary,
    extract_client_ip,
    extract_rate_limit_ip,
    login_user,
    register_user,
    request_password_reset,
    resend_verification,
    reset_password_with_token,
    revoke_session,
    update_profile,
    verify_email_token,
)
from app.modules.skillbarter.models import LedgerTransaction, Wallet

router = APIRouter()


@router.post("/auth/register", response_model=RegisterResponse, status_code=201, tags=["auth"])
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_sender: EmailSender = Depends(get_email_sender),
) -> RegisterResponse:
    enforce_rate_limit(db, rule=AUTH_REGISTER_LIMIT, ip_address=extract_rate_limit_ip(request))
    user = register_user(
        db,
        payload,
        email_sender=email_sender,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    msg = (
        "Account created. Check the backend console for your verification link."
        if payload.role == "candidate"
        else (
            "Recruiter account created and pending admin approval. "
            "Check the backend console for your email verification link."
        )
    )
    return RegisterResponse(message=msg, user=user)


@router.post("/auth/verify-email", response_model=GenericMessageResponse, tags=["auth"])
def verify_email(
    payload: TokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    verify_email_token(
        db,
        payload.token,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    return GenericMessageResponse(
        message=(
            "Email ownership verified. "
            "Identity review and skill verification remain separate statuses."
        )
    )


@router.post("/auth/resend-verification", response_model=GenericMessageResponse, tags=["auth"])
def resend_verify(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_sender: EmailSender = Depends(get_email_sender),
) -> GenericMessageResponse:
    enforce_rate_limit(
        db,
        rule=AUTH_RESEND_VERIFY_LIMIT,
        ip_address=extract_rate_limit_ip(request),
        email=payload.email,
    )
    resend_verification(db, payload.email, email_sender=email_sender)
    return GenericMessageResponse(
        message=(
            "If an unverified account exists for that email, "
            "a verification link was sent to the dev console."
        )
    )


@router.post("/auth/login", response_model=UserSummaryResponse, tags=["auth"])
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    enforce_rate_limit(
        db,
        rule=AUTH_LOGIN_LIMIT,
        ip_address=extract_rate_limit_ip(request),
        email=payload.email,
    )
    result = login_user(
        db,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("User-Agent"),
        ip_address=extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=result.raw_session_token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        path="/",
    )
    return result.user


@router.post("/auth/logout", response_model=GenericMessageResponse, tags=["auth"])
def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    revoke_session(
        db,
        auth.session,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    settings = get_settings()
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
    )
    return GenericMessageResponse(message="Signed out.")


@router.get("/auth/me", response_model=UserSummaryResponse, tags=["auth"])
def me(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    return build_user_summary(db, auth.user, csrf_token=auth.csrf_token)


@router.post("/auth/forgot-password", response_model=GenericMessageResponse, tags=["auth"])
def forgot_password(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_sender: EmailSender = Depends(get_email_sender),
) -> GenericMessageResponse:
    enforce_rate_limit(
        db, rule=AUTH_FORGOT_PASSWORD_LIMIT, ip_address=extract_rate_limit_ip(request)
    )
    request_password_reset(db, payload.email, email_sender=email_sender)
    return GenericMessageResponse(
        message=(
            "If an account matches that email, "
            "a password reset link was printed to the dev console."
        )
    )


@router.post("/auth/reset-password", response_model=GenericMessageResponse, tags=["auth"])
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> GenericMessageResponse:
    enforce_rate_limit(
        db, rule=AUTH_RESET_PASSWORD_LIMIT, ip_address=extract_rate_limit_ip(request)
    )
    reset_password_with_token(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    return GenericMessageResponse(
        message="Password updated and all previous sessions revoked. Please sign in."
    )


@router.get("/profile", response_model=ProfileResponse, tags=["profile"])
def get_profile(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return build_profile_response(db, auth.user)


@router.patch("/profile", response_model=ProfileResponse, tags=["profile"])
def patch_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return update_profile(
        db,
        auth.user,
        payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/wallet", response_model=WalletSummary, tags=["wallet"])
def get_wallet(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> WalletSummary:
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == auth.user.id))
    if wallet is None:
        raise AppError(
            status_code=404,
            code="WALLET_NOT_FOUND",
            message="No time-credit wallet is associated with this account.",
        )
    return WalletSummary(
        balance_minutes=wallet.balance_minutes,
        reserved_minutes=wallet.reserved_minutes,
        available_minutes=wallet.balance_minutes - wallet.reserved_minutes,
        updated_at=wallet.updated_at,
    )


@router.get("/wallet/ledger", response_model=LedgerPageResponse, tags=["wallet"])
def get_wallet_ledger(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> LedgerPageResponse:
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == auth.user.id))
    if wallet is None:
        raise AppError(
            status_code=404,
            code="WALLET_NOT_FOUND",
            message="No time-credit wallet is associated with this account.",
        )
    total = int(
        db.scalar(
            select(func.count(LedgerTransaction.id)).where(
                LedgerTransaction.wallet_id == wallet.id
            )
        )
        or 0
    )
    rows = db.scalars(
        select(LedgerTransaction)
        .where(LedgerTransaction.wallet_id == wallet.id)
        .order_by(desc(LedgerTransaction.created_at), desc(LedgerTransaction.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        LedgerItemResponse(
            id=row.id,
            session_id=row.session_id,
            transfer_group_id=row.transfer_group_id,
            idempotency_key=row.idempotency_key,
            tx_type=row.tx_type,
            delta_minutes=row.delta_minutes,
            reserved_delta_minutes=row.reserved_delta_minutes,
            balance_after_minutes=row.balance_after_minutes,
            reserved_after_minutes=row.reserved_after_minutes,
            description=row.description,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return LedgerPageResponse(items=items, page=page, page_size=page_size, total=total)


@router.get("/recruiter/status", tags=["recruiter"])
def recruiter_status(
    auth: AuthContext = Depends(require_approved_recruiter),
) -> dict[str, object]:
    """Gate check proving pending recruiters are blocked until admin approval."""
    return {
        "recruiter_user_id": str(auth.user.id),
        "recruiter_approval_status": auth.user.recruiter_approval_status,
        "can_publish_jobs": True,
    }
