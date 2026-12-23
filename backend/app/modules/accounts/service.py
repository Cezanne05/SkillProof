"""Accounts domain service: registration, tokens, sessions, roles, wallet grant, profile."""

import ipaddress
import uuid
from dataclasses import dataclass
from urllib.parse import urlparse

from fastapi import Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    burn_password_check,
    constant_time_equals,
    derive_csrf_token,
    expires_in,
    generate_opaque_token,
    hash_password,
    sha256_hex,
    utc_now,
    verify_password,
)
from app.infra.email import EmailSender
from app.modules.accounts.models import (
    AuthToken,
    CandidateProfile,
    Role,
    User,
    UserRole,
    UserSession,
)
from app.modules.accounts.schemas import (
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    UserSummaryResponse,
    VerificationStatuses,
    WalletSummary,
)
from app.modules.audit.service import record_audit_event
from app.modules.skillbarter.models import LedgerTransaction, Wallet


def extract_client_ip(request: Request) -> str | None:
    """Return a valid IPv4/IPv6 string for PostgreSQL INET columns, else None."""
    host = request.client.host if request.client else None
    if not host:
        return None
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        return None


def extract_rate_limit_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


def get_role_codes(user: User) -> list[str]:
    return sorted({ur.role.code for ur in user.user_roles})


def get_identity_review_status(db: Session, user_id: uuid.UUID) -> str:
    """Return latest manual identity review status from identity_reviews."""
    from app.modules.identity.service import get_latest_identity_status

    return get_latest_identity_status(db, user_id)


def get_verified_skills_count(db: Session, user_id: uuid.UUID) -> int:
    """Return count of verified skills from candidate_skills."""
    from app.modules.assessments.service import count_verified_skills

    return count_verified_skills(db, user_id)


def get_wallet_summary(db: Session, user_id: uuid.UUID) -> WalletSummary | None:
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
    if wallet is None:
        return None
    return WalletSummary(
        balance_minutes=wallet.balance_minutes,
        reserved_minutes=wallet.reserved_minutes,
        available_minutes=wallet.balance_minutes - wallet.reserved_minutes,
        updated_at=wallet.updated_at,
    )


def build_user_summary(
    db: Session, user: User, *, csrf_token: str | None = None
) -> UserSummaryResponse:
    roles = get_role_codes(user)
    statuses = VerificationStatuses(
        email_verified=user.email_verified_at is not None,
        email_verified_at=user.email_verified_at,
        identity_review_status=get_identity_review_status(db, user.id),  # type: ignore[arg-type]
        verified_skills_count=get_verified_skills_count(db, user.id),
    )
    return UserSummaryResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        display_name=user.display_name,
        roles=roles,
        recruiter_approval_status=user.recruiter_approval_status,
        statuses=statuses,
        wallet=get_wallet_summary(db, user.id) if "candidate" in roles else None,
        csrf_token=csrf_token,
    )


def grant_role(
    db: Session, user: User, role_code: str, *, granted_by: uuid.UUID | None = None
) -> None:
    role = db.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        raise AppError(
            status_code=500,
            code="ROLE_MISSING",
            message=f"Required role '{role_code}' is missing from database.",
        )
    existing = db.scalar(
        select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == role.id)
    )
    if existing is None:
        db.add(UserRole(user_id=user.id, role_id=role.id, granted_by=granted_by))


def ensure_wallet_with_signup_grant(
    db: Session,
    user: User,
    *,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> Wallet:
    """Create candidate wallet with append-only initial credit grant (idempotent)."""
    settings = get_settings()
    existing = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
    if existing is not None:
        return existing

    grant_minutes = settings.new_user_signup_minutes
    wallet = Wallet(
        user_id=user.id,
        balance_minutes=grant_minutes,
        reserved_minutes=0,
    )
    db.add(wallet)
    db.flush()

    if grant_minutes > 0:
        db.add(
            LedgerTransaction(
                wallet_id=wallet.id,
                transfer_group_id=uuid.uuid4(),
                idempotency_key=f"signup_grant:{user.id}",
                tx_type="signup_grant",
                delta_minutes=grant_minutes,
                reserved_delta_minutes=0,
                balance_after_minutes=grant_minutes,
                reserved_after_minutes=0,
                description="Initial SkillBarter welcome credits",
                created_by=user.id,
            )
        )
        record_audit_event(
            db,
            action="wallet.signup_grant_issued",
            entity_type="wallet",
            entity_id=wallet.id,
            actor_user_id=user.id,
            actor_role_snapshot="candidate",
            metadata={"grant_minutes": grant_minutes},
            request_id=request_id,
            ip_address=ip_address,
        )
    return wallet


def issue_auth_token(
    db: Session,
    *,
    user_id: uuid.UUID,
    purpose: str,
    ttl_hours: int = 0,
    ttl_minutes: int = 0,
    target_email: str | None = None,
) -> str:
    raw_token = generate_opaque_token(32)
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=sha256_hex(raw_token),
            target_email=target_email,
            expires_at=expires_in(hours=ttl_hours, minutes=ttl_minutes),
        )
    )
    return raw_token


def send_verification_email(email_sender: EmailSender, *, to_email: str, raw_token: str) -> None:
    origin = get_settings().frontend_origin.rstrip("/")
    link = f"{origin}/auth/verify-email?token={raw_token}"
    email_sender.send(
        to_email=to_email,
        subject="Verify your SkillProof email",
        body=(
            "Welcome to SkillProof.\n\n"
            f"Verify your email address by opening:\n{link}\n\n"
            "Note: Email verification confirms account ownership only. "
            "Identity review and skill verification are separate statuses."
        ),
    )


def send_password_reset_email(email_sender: EmailSender, *, to_email: str, raw_token: str) -> None:
    origin = get_settings().frontend_origin.rstrip("/")
    link = f"{origin}/auth/reset-password?token={raw_token}"
    email_sender.send(
        to_email=to_email,
        subject="Reset your SkillProof password",
        body=(
            "A password reset was requested for your SkillProof account.\n\n"
            f"Set a new password by opening:\n{link}\n\n"
            "If you did not request this, you can safely ignore this message."
        ),
    )


def load_user_with_roles(db: Session, user_id: uuid.UUID) -> User | None:
    return db.scalar(
        select(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role), joinedload(User.profile))
        .where(User.id == user_id)
    )


def register_user(
    db: Session,
    payload: RegisterRequest,
    *,
    email_sender: EmailSender,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> UserSummaryResponse:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists.",
        )

    settings = get_settings()
    now = utc_now()
    recruiter_status = "pending" if payload.role == "recruiter" else "not_applicable"

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        display_name=payload.display_name,
        email_verified_at=None,
        age_confirmed_18_plus=True,
        age_confirmed_at=now,
        recruiter_approval_status=recruiter_status,
        is_active=True,
    )
    db.add(user)
    db.flush()

    grant_role(db, user, payload.role)
    db.add(CandidateProfile(user_id=user.id))

    if payload.role == "candidate":
        ensure_wallet_with_signup_grant(db, user, request_id=request_id, ip_address=ip_address)

    raw_verify_token = issue_auth_token(
        db,
        user_id=user.id,
        purpose="email_verify",
        ttl_hours=settings.auth_verify_token_ttl_hours,
        target_email=user.email,
    )
    record_audit_event(
        db,
        action="account.registered",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role_snapshot=payload.role,
        metadata={"role": payload.role, "recruiter_approval_status": recruiter_status},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()

    send_verification_email(email_sender, to_email=user.email, raw_token=raw_verify_token)
    hydrated = load_user_with_roles(db, user.id)
    assert hydrated is not None
    return build_user_summary(db, hydrated)


def verify_email_token(
    db: Session,
    raw_token: str,
    *,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    token_hash = sha256_hex(raw_token)
    now = utc_now()
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == "email_verify",
        )
    )
    if token_row is None or token_row.consumed_at is not None or token_row.expires_at <= now:
        raise AppError(
            status_code=400,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="This verification link is invalid or has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None:
        raise AppError(status_code=400, code="INVALID_OR_EXPIRED_TOKEN", message="Invalid token.")

    token_row.consumed_at = now
    if user.email_verified_at is None:
        user.email_verified_at = now
    record_audit_event(
        db,
        action="account.email_verified",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        metadata={},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()


def resend_verification(
    db: Session,
    email: str,
    *,
    email_sender: EmailSender,
) -> None:
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or user.email_verified_at is not None:
        return
    settings = get_settings()
    raw_token = issue_auth_token(
        db,
        user_id=user.id,
        purpose="email_verify",
        ttl_hours=settings.auth_verify_token_ttl_hours,
        target_email=user.email,
    )
    db.commit()
    send_verification_email(email_sender, to_email=user.email, raw_token=raw_token)


@dataclass
class AuthSessionResult:
    raw_session_token: str
    csrf_token: str
    user: UserSummaryResponse


def login_user(
    db: Session,
    *,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
    request_id: str | None = None,
) -> AuthSessionResult:
    user = db.scalar(
        select(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .where(User.email == email)
    )
    if user is None:
        burn_password_check(password)
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if not verify_password(password, user.password_hash) or not user.is_active:
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    settings = get_settings()
    raw_session = generate_opaque_token(32)
    csrf_token = derive_csrf_token(raw_session)

    db.add(
        UserSession(
            user_id=user.id,
            session_token_hash=sha256_hex(raw_session),
            csrf_token_hash=sha256_hex(csrf_token),
            expires_at=expires_in(hours=settings.session_ttl_hours),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=ip_address,
        )
    )
    record_audit_event(
        db,
        action="account.login",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role_snapshot=",".join(get_role_codes(user)),
        metadata={},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()

    return AuthSessionResult(
        raw_session_token=raw_session,
        csrf_token=csrf_token,
        user=build_user_summary(db, user, csrf_token=csrf_token),
    )


def revoke_session(
    db: Session,
    session_row: UserSession,
    *,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    session_row.revoked_at = utc_now()
    record_audit_event(
        db,
        action="account.logout",
        entity_type="user",
        entity_id=session_row.user_id,
        actor_user_id=session_row.user_id,
        metadata={},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()


def request_password_reset(
    db: Session,
    email: str,
    *,
    email_sender: EmailSender,
) -> None:
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        return
    settings = get_settings()
    raw_token = issue_auth_token(
        db,
        user_id=user.id,
        purpose="password_reset",
        ttl_minutes=settings.auth_reset_token_ttl_min,
        target_email=user.email,
    )
    db.commit()
    send_password_reset_email(email_sender, to_email=user.email, raw_token=raw_token)


def reset_password_with_token(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    token_hash = sha256_hex(raw_token)
    now = utc_now()
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == "password_reset",
        )
    )
    if token_row is None or token_row.consumed_at is not None or token_row.expires_at <= now:
        raise AppError(
            status_code=400,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="This password reset link is invalid or has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None:
        raise AppError(status_code=400, code="INVALID_OR_EXPIRED_TOKEN", message="Invalid token.")

    user.password_hash = hash_password(new_password)
    token_row.consumed_at = now
    # Revoke every active session so compromised sessions cannot persist.
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_audit_event(
        db,
        action="account.password_reset",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        metadata={"revoked_all_sessions": True},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()


def verify_origin_header(request: Request) -> None:
    """Validate Origin/Referer when present on state-changing cookie requests."""
    origin = request.headers.get("Origin")
    if not origin:
        return
    parsed_origin = urlparse(origin)
    origin_pair = (parsed_origin.scheme, parsed_origin.netloc)

    allowed = set()
    cfg_origin = urlparse(get_settings().frontend_origin)
    allowed.add((cfg_origin.scheme, cfg_origin.netloc))
    allowed.add((request.url.scheme, request.url.netloc))

    if origin_pair not in allowed:
        raise AppError(
            status_code=403,
            code="CSRF_ORIGIN_MISMATCH",
            message="Cross-origin state-changing request rejected.",
        )


def verify_csrf_token(session_row: UserSession, header_token: str | None) -> None:
    if not header_token:
        raise AppError(
            status_code=403,
            code="CSRF_TOKEN_MISSING",
            message="Missing X-CSRF-Token header.",
        )
    if not constant_time_equals(sha256_hex(header_token), session_row.csrf_token_hash):
        raise AppError(
            status_code=403,
            code="CSRF_TOKEN_INVALID",
            message="Invalid CSRF token.",
        )


def build_profile_response(db: Session, user: User) -> ProfileResponse:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    statuses = VerificationStatuses(
        email_verified=user.email_verified_at is not None,
        email_verified_at=user.email_verified_at,
        identity_review_status=get_identity_review_status(db, user.id),  # type: ignore[arg-type]
        verified_skills_count=get_verified_skills_count(db, user.id),
    )
    return ProfileResponse(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        display_name=user.display_name,
        roles=get_role_codes(user),
        recruiter_approval_status=user.recruiter_approval_status,
        statuses=statuses,
        headline=profile.headline,
        bio=profile.bio,
        location=profile.location,
        portfolio_url=profile.portfolio_url,
        is_accepting_learners=profile.is_accepting_learners,
        preferred_teaching_mode=profile.preferred_teaching_mode,  # type: ignore[arg-type]
        show_score_on_public_credential=profile.show_score_on_public_credential,
        updated_at=profile.updated_at,
    )


def update_profile(
    db: Session,
    user: User,
    payload: ProfileUpdateRequest,
    *,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> ProfileResponse:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        db.flush()

    data = payload.model_dump(exclude_unset=True)
    if "display_name" in data and data["display_name"] is not None:
        user.display_name = data["display_name"].strip()
    for field in (
        "headline",
        "bio",
        "location",
        "portfolio_url",
        "is_accepting_learners",
        "preferred_teaching_mode",
        "show_score_on_public_credential",
    ):
        if field in data and data[field] is not None:
            setattr(profile, field, data[field])
        elif field in ("headline", "bio", "location", "portfolio_url") and field in data:
            setattr(profile, field, None)

    record_audit_event(
        db,
        action="profile.updated",
        entity_type="candidate_profile",
        entity_id=user.id,
        actor_user_id=user.id,
        metadata={"updated_fields": sorted(data.keys())},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(profile)
    db.refresh(user)
    return build_profile_response(db, user)
