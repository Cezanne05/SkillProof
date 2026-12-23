"""Identity review service: college email, private doc upload, manual review, 90-day purge."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import sha256_hex, utc_now
from app.infra.email import EmailSender
from app.infra.file_validation import ValidatedUpload
from app.infra.storage import StorageBackend
from app.modules.accounts.models import AuthToken, User
from app.modules.accounts.service import issue_auth_token
from app.modules.audit.service import record_audit_event
from app.modules.identity.models import IdentityReview
from app.modules.identity.schemas import (
    AdminIdentityReviewItem,
    AdminIdentityReviewPage,
    IdentityReviewResponse,
    PurgeResponse,
)


def _retention_delete_after(review: IdentityReview) -> datetime | None:
    if review.evidence_type != "institutional_document" or review.decided_at is None:
        return None
    return review.decided_at + timedelta(days=get_settings().identity_doc_retention_days)


def _to_review_response(review: IdentityReview) -> IdentityReviewResponse:
    return IdentityReviewResponse(
        id=review.id,
        user_id=review.user_id,
        evidence_type=review.evidence_type,  # type: ignore[arg-type]
        college_email=review.college_email,
        college_email_confirmed_at=review.college_email_confirmed_at,
        document_original_name=review.document_original_name,
        document_mime_type=review.document_mime_type,
        document_size_bytes=review.document_size_bytes,
        document_sha256=review.document_sha256,
        document_available=(
            review.document_storage_key is not None and review.document_deleted_at is None
        ),
        document_deleted_at=review.document_deleted_at,
        status=review.status,  # type: ignore[arg-type]
        decision_notes=review.decision_notes,
        decided_at=review.decided_at,
        retention_delete_after=_retention_delete_after(review),
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


def get_latest_identity_status(db: Session, user_id: uuid.UUID) -> str:
    latest = db.scalar(
        select(IdentityReview.status)
        .where(IdentityReview.user_id == user_id)
        .order_by(desc(IdentityReview.created_at), desc(IdentityReview.id))
        .limit(1)
    )
    return latest if latest is not None else "not_submitted"


def _assert_can_submit(db: Session, user_id: uuid.UUID) -> None:
    existing_approved = db.scalar(
        select(IdentityReview.id)
        .where(IdentityReview.user_id == user_id, IdentityReview.status == "approved")
        .limit(1)
    )
    if existing_approved is not None:
        raise AppError(
            status_code=409,
            code="IDENTITY_ALREADY_APPROVED",
            message="Your identity review has already been approved.",
        )
    existing_pending = db.scalar(
        select(IdentityReview.id)
        .where(IdentityReview.user_id == user_id, IdentityReview.status == "pending")
        .limit(1)
    )
    if existing_pending is not None:
        raise AppError(
            status_code=409,
            code="IDENTITY_REVIEW_PENDING",
            message="You already have an identity review pending administrator decision.",
        )


def _validate_college_domain(email: str) -> None:
    settings = get_settings()
    domain = email.rsplit("@", 1)[-1].lower()
    allowed = settings.allowed_college_domains
    if not any(domain.endswith(suffix) for suffix in allowed):
        raise AppError(
            status_code=422,
            code="NON_COLLEGE_EMAIL_DOMAIN",
            message=(
                f"College email domain '{domain}' is not in the configured allow-list "
                f"({', '.join(allowed)}). Upload an institutional document instead."
            ),
        )


def list_my_reviews(db: Session, user_id: uuid.UUID) -> list[IdentityReviewResponse]:
    rows = db.scalars(
        select(IdentityReview)
        .where(IdentityReview.user_id == user_id)
        .order_by(desc(IdentityReview.created_at), desc(IdentityReview.id))
    ).all()
    return [_to_review_response(row) for row in rows]


def submit_college_email_review(
    db: Session,
    *,
    user: User,
    college_email: str,
    email_sender: EmailSender,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> IdentityReviewResponse:
    _assert_can_submit(db, user.id)
    _validate_college_domain(college_email)

    settings = get_settings()
    review = IdentityReview(
        user_id=user.id,
        evidence_type="college_email",
        college_email=college_email,
        status="pending",
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=409,
            code="IDENTITY_REVIEW_PENDING",
            message="You already have an identity review pending administrator decision.",
        ) from exc

    raw_token = issue_auth_token(
        db,
        user_id=user.id,
        purpose="college_email_verify",
        ttl_hours=settings.auth_verify_token_ttl_hours,
        target_email=college_email,
    )
    record_audit_event(
        db,
        action="identity_review.college_email_submitted",
        entity_type="identity_review",
        entity_id=review.id,
        actor_user_id=user.id,
        metadata={"college_email_domain": college_email.rsplit("@", 1)[-1]},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(review)

    origin = settings.frontend_origin.rstrip("/")
    link = f"{origin}/identity/confirm-college-email?token={raw_token}"
    email_sender.send(
        to_email=college_email,
        subject="Confirm your college email for SkillProof identity review",
        body=(
            "Confirm ownership of this institutional email address by opening:\n"
            f"{link}\n\n"
            "Note: Confirming this email still requires manual administrator review "
            "before your identity review status becomes approved."
        ),
    )
    return _to_review_response(review)


def confirm_college_email_token(
    db: Session,
    *,
    raw_token: str,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> IdentityReviewResponse:
    token_hash = sha256_hex(raw_token)
    now = utc_now()
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == "college_email_verify",
        )
    )
    if token_row is None or token_row.consumed_at is not None or token_row.expires_at <= now:
        raise AppError(
            status_code=400,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="This college email confirmation link is invalid or has expired.",
        )

    review = db.scalar(
        select(IdentityReview).where(
            IdentityReview.user_id == token_row.user_id,
            IdentityReview.evidence_type == "college_email",
            IdentityReview.college_email == token_row.target_email,
            IdentityReview.status == "pending",
        )
    )
    if review is None:
        raise AppError(
            status_code=404,
            code="REVIEW_NOT_FOUND",
            message="No matching pending college email identity review found.",
        )

    token_row.consumed_at = now
    review.college_email_confirmed_at = now
    # Never auto-approve: stays 'pending' for manual admin review.
    record_audit_event(
        db,
        action="identity_review.college_email_confirmed",
        entity_type="identity_review",
        entity_id=review.id,
        actor_user_id=review.user_id,
        metadata={"status_remains": "pending"},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(review)
    return _to_review_response(review)


def submit_institutional_document(
    db: Session,
    *,
    user: User,
    upload: ValidatedUpload,
    storage: StorageBackend,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> IdentityReviewResponse:
    _assert_can_submit(db, user.id)

    storage_key, sha256_digest = storage.put_bytes(
        namespace="identity_docs",
        data=upload.data,
        suffix=upload.extension,
    )
    review = IdentityReview(
        user_id=user.id,
        evidence_type="institutional_document",
        document_storage_key=storage_key,
        document_original_name=upload.original_filename,
        document_mime_type=upload.mime_type,
        document_size_bytes=len(upload.data),
        document_sha256=sha256_digest,
        status="pending",
    )
    db.add(review)
    try:
        db.flush()
        record_audit_event(
            db,
            action="identity_review.document_submitted",
            entity_type="identity_review",
            entity_id=review.id,
            actor_user_id=user.id,
            metadata={
                "mime_type": upload.mime_type,
                "size_bytes": len(upload.data),
                "sha256": sha256_digest,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(review)
    except IntegrityError as exc:
        db.rollback()
        storage.delete(storage_key)
        raise AppError(
            status_code=409,
            code="IDENTITY_REVIEW_PENDING",
            message="You already have an identity review pending administrator decision.",
        ) from exc
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise

    return _to_review_response(review)


def get_authorized_document_bytes(
    db: Session,
    *,
    review_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
    storage: StorageBackend,
) -> tuple[bytes, str, str]:
    review = db.get(IdentityReview, review_id)
    if review is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Identity review not found.")

    is_owner = review.user_id == caller.id
    is_admin = "admin" in caller_roles
    if not (is_owner or is_admin):
        # Return 404 so private review existence is not leaked across users.
        raise AppError(status_code=404, code="NOT_FOUND", message="Identity review not found.")

    if review.evidence_type != "institutional_document":
        raise AppError(
            status_code=404,
            code="NO_DOCUMENT",
            message="This identity review has no attached document.",
        )
    if review.document_deleted_at is not None or review.document_storage_key is None:
        raise AppError(
            status_code=410,
            code="DOCUMENT_PURGED",
            message="This identity document was deleted per the 90-day retention policy.",
        )
    try:
        content = storage.read_bytes(review.document_storage_key)
    except FileNotFoundError as exc:
        raise AppError(
            status_code=404,
            code="FILE_NOT_FOUND",
            message="Stored identity document could not be found.",
        ) from exc

    return (
        content,
        review.document_mime_type or "application/octet-stream",
        review.document_original_name or "identity-document",
    )


def admin_list_identity_reviews(
    db: Session,
    *,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> AdminIdentityReviewPage:
    query = select(IdentityReview, User).join(User, User.id == IdentityReview.user_id)
    count_query = select(func.count(IdentityReview.id))

    if status_filter and status_filter != "all":
        query = query.where(IdentityReview.status == status_filter)
        count_query = count_query.where(IdentityReview.status == status_filter)

    total = int(db.scalar(count_query) or 0)
    rows = db.execute(
        query.order_by(desc(IdentityReview.created_at), desc(IdentityReview.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items: list[AdminIdentityReviewItem] = []
    for review, candidate in rows:
        base = _to_review_response(review)
        items.append(
            AdminIdentityReviewItem(
                **base.model_dump(),
                candidate_email=candidate.email,
                candidate_full_name=candidate.full_name,
                candidate_display_name=candidate.display_name,
                email_verified=candidate.email_verified_at is not None,
            )
        )

    return AdminIdentityReviewPage(items=items, page=page, page_size=page_size, total=total)


def admin_decide_identity_review(
    db: Session,
    *,
    review_id: uuid.UUID,
    admin_user: User,
    decision: str,
    decision_notes: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> IdentityReviewResponse:
    review = db.scalar(
        select(IdentityReview).where(IdentityReview.id == review_id).with_for_update()
    )
    if review is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Identity review not found.")
    if review.status != "pending":
        raise AppError(
            status_code=409,
            code="REVIEW_ALREADY_DECIDED",
            message=f"This identity review has already been marked '{review.status}'.",
        )
    if (
        decision == "approved"
        and review.evidence_type == "college_email"
        and review.college_email_confirmed_at is None
    ):
        raise AppError(
            status_code=409,
            code="COLLEGE_EMAIL_NOT_CONFIRMED",
            message=(
                "The candidate must confirm ownership of their college email "
                "before it can be approved."
            ),
        )

    review.status = decision
    review.reviewer_user_id = admin_user.id
    review.decision_notes = (decision_notes or "").strip() or None
    review.decided_at = utc_now()

    record_audit_event(
        db,
        action=f"identity_review.{decision}",
        entity_type="identity_review",
        entity_id=review.id,
        actor_user_id=admin_user.id,
        actor_role_snapshot="admin",
        metadata={
            "target_user_id": str(review.user_id),
            "evidence_type": review.evidence_type,
        },
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(review)
    return _to_review_response(review)


def purge_expired_identity_documents(
    db: Session,
    *,
    storage: StorageBackend,
    dry_run: bool = False,
    actor_user_id: uuid.UUID | None = None,
    now: datetime | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> PurgeResponse:
    settings = get_settings()
    current = now or utc_now()
    cutoff = current - timedelta(days=settings.identity_doc_retention_days)

    rows = db.scalars(
        select(IdentityReview).where(
            IdentityReview.evidence_type == "institutional_document",
            IdentityReview.status.in_(("approved", "rejected")),
            IdentityReview.decided_at.is_not(None),
            IdentityReview.decided_at <= cutoff,
            IdentityReview.document_storage_key.is_not(None),
            IdentityReview.document_deleted_at.is_(None),
        )
    ).all()

    eligible = len(rows)
    if dry_run:
        return PurgeResponse(
            dry_run=True,
            retention_days=settings.identity_doc_retention_days,
            eligible_count=eligible,
            purged_count=0,
            missing_file_count=0,
        )

    purged = 0
    missing = 0
    for review in rows:
        key = review.document_storage_key
        assert key is not None
        deleted = storage.delete(key)
        if not deleted:
            missing += 1
        review.document_storage_key = None
        review.document_deleted_at = current
        purged += 1
        record_audit_event(
            db,
            action="identity_review.document_purged",
            entity_type="identity_review",
            entity_id=review.id,
            actor_user_id=actor_user_id,
            actor_role_snapshot="admin" if actor_user_id else "system",
            metadata={
                "target_user_id": str(review.user_id),
                "file_existed": deleted,
                "retention_days": settings.identity_doc_retention_days,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

    db.commit()
    return PurgeResponse(
        dry_run=False,
        retention_days=settings.identity_doc_retention_days,
        eligible_count=eligible,
        purged_count=purged,
        missing_file_count=missing,
    )
