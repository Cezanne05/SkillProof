"""Identity review API endpoints (candidate & admin)."""

import uuid

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.infra.email import EmailSender
from app.infra.file_validation import IDENTITY_DOC_ALLOWED_EXTS, read_upload_bounded
from app.infra.storage import LocalPrivateStorage, StorageBackend
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    get_email_sender,
    require_csrf,
    require_email_verified,
    require_roles,
)
from app.modules.accounts.service import extract_client_ip
from app.modules.identity.schemas import (
    AdminIdentityReviewPage,
    CollegeEmailConfirmRequest,
    CollegeEmailSubmitRequest,
    IdentityDecisionRequest,
    IdentityReviewResponse,
    PurgeRequest,
    PurgeResponse,
)
from app.modules.identity.service import (
    admin_decide_identity_review,
    admin_list_identity_reviews,
    confirm_college_email_token,
    get_authorized_document_bytes,
    list_my_reviews,
    purge_expired_identity_documents,
    submit_college_email_review,
    submit_institutional_document,
)

router = APIRouter()


def get_storage() -> StorageBackend:
    return LocalPrivateStorage(get_settings().private_storage_root)


@router.get("/identity/reviews/me", response_model=list[IdentityReviewResponse], tags=["identity"])
def get_my_identity_reviews(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[IdentityReviewResponse]:
    return list_my_reviews(db, auth.user.id)


@router.post(
    "/identity/college-email",
    response_model=IdentityReviewResponse,
    status_code=201,
    tags=["identity"],
)
def post_college_email(
    payload: CollegeEmailSubmitRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
    email_sender: EmailSender = Depends(get_email_sender),
) -> IdentityReviewResponse:
    return submit_college_email_review(
        db,
        user=auth.user,
        college_email=payload.college_email,
        email_sender=email_sender,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.post(
    "/identity/college-email/confirm",
    response_model=IdentityReviewResponse,
    tags=["identity"],
)
def post_confirm_college_email(
    payload: CollegeEmailConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> IdentityReviewResponse:
    return confirm_college_email_token(
        db,
        raw_token=payload.token,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.post(
    "/identity/document",
    response_model=IdentityReviewResponse,
    status_code=201,
    tags=["identity"],
)
async def post_identity_document(
    request: Request,
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> IdentityReviewResponse:
    validated = await read_upload_bounded(
        file,
        max_bytes=get_settings().max_identity_doc_bytes,
        allowed_exts=IDENTITY_DOC_ALLOWED_EXTS,
        label="identity document",
    )
    return submit_institutional_document(
        db,
        user=auth.user,
        upload=validated,
        storage=storage,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/identity/reviews/{review_id}/document", tags=["identity"])
def download_identity_document(
    review_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    content, mime_type, filename = get_authorized_document_bytes(
        db,
        review_id=review_id,
        caller=auth.user,
        caller_roles=auth.roles,
        storage=storage,
    )
    safe_header_name = filename.replace('"', "_")
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_header_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/admin/identity-reviews", response_model=AdminIdentityReviewPage, tags=["admin"])
def list_admin_identity_reviews(
    status: str | None = Query(default=None, pattern="^(all|pending|approved|rejected)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminIdentityReviewPage:
    return admin_list_identity_reviews(db, status_filter=status, page=page, page_size=page_size)


@router.post(
    "/admin/identity-reviews/{review_id}/decide",
    response_model=IdentityReviewResponse,
    tags=["admin"],
)
def decide_admin_identity_review(
    review_id: uuid.UUID,
    payload: IdentityDecisionRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> IdentityReviewResponse:
    return admin_decide_identity_review(
        db,
        review_id=review_id,
        admin_user=auth.user,
        decision=payload.decision,
        decision_notes=payload.decision_notes,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.post("/admin/identity-reviews/purge-expired", response_model=PurgeResponse, tags=["admin"])
def purge_admin_identity_docs(
    payload: PurgeRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> PurgeResponse:
    return purge_expired_identity_documents(
        db,
        storage=storage,
        dry_run=payload.dry_run,
        actor_user_id=auth.user.id,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
