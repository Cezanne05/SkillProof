"""Assessments & scoring configuration API routes."""

import json
import uuid

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.infra.file_validation import EVIDENCE_ALLOWED_EXTS, read_upload_bounded
from app.infra.storage import StorageBackend
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
    require_email_verified,
    require_roles,
)
from app.modules.accounts.service import extract_client_ip
from app.modules.assessments.schemas import (
    AssessmentAttemptResponse,
    AssessmentDetailResponse,
    AssessmentSummaryResponse,
    ScoringConfigCreateRequest,
    ScoringConfigResponse,
)
from app.modules.assessments.service import (
    create_scoring_config_version,
    download_attempt_attachment,
    get_active_scoring_config,
    get_assessment_public,
    list_assessments_for_candidate,
    list_my_attempts,
    list_scoring_configs,
    submit_assessment_attempt,
    to_config_response,
)
from app.modules.identity.router import get_storage

router = APIRouter()


@router.get("/scoring-config/active", response_model=ScoringConfigResponse, tags=["assessments"])
def get_active_config(
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ScoringConfigResponse:
    return to_config_response(get_active_scoring_config(db))


@router.get("/admin/scoring-configs", response_model=list[ScoringConfigResponse], tags=["admin"])
def admin_list_configs(
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[ScoringConfigResponse]:
    return list_scoring_configs(db)


@router.post(
    "/admin/scoring-configs",
    response_model=ScoringConfigResponse,
    status_code=201,
    tags=["admin"],
)
def admin_create_config(
    payload: ScoringConfigCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ScoringConfigResponse:
    return create_scoring_config_version(
        db,
        payload=payload,
        admin_user=auth.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/assessments", response_model=list[AssessmentSummaryResponse], tags=["assessments"])
def get_assessments(
    auth: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> list[AssessmentSummaryResponse]:
    return list_assessments_for_candidate(db, auth.user.id)


@router.get(
    "/assessments/attempts/me",
    response_model=list[AssessmentAttemptResponse],
    tags=["assessments"],
)
def get_my_assessment_attempts(
    auth: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> list[AssessmentAttemptResponse]:
    return list_my_attempts(db, auth.user.id)


@router.get("/assessments/{skill_slug}", response_model=AssessmentDetailResponse, tags=["assessments"])
def get_assessment_by_skill(
    skill_slug: str,
    _auth: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    return get_assessment_public(db, skill_slug)


@router.post(
    "/assessments/{skill_slug}/attempts",
    response_model=AssessmentAttemptResponse,
    status_code=201,
    tags=["assessments"],
)
async def post_assessment_attempt(
    skill_slug: str,
    request: Request,
    answers_json: str = Form(...),
    task_submission_text: str = Form(...),
    attachment: UploadFile | None = File(default=None),
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> AssessmentAttemptResponse:
    try:
        parsed_answers = json.loads(answers_json)
        if not isinstance(parsed_answers, dict):
            raise ValueError("answers_json must be an object")
        answers = {str(k): str(v) for k, v in parsed_answers.items()}
    except Exception as exc:
        raise AppError(
            status_code=422,
            code="INVALID_ANSWERS",
            message="answers_json must be a valid JSON object mapping question IDs to options.",
        ) from exc

    validated_attachment = None
    if attachment is not None and attachment.filename:
        validated_attachment = await read_upload_bounded(
            attachment,
            max_bytes=get_settings().max_evidence_upload_bytes,
            allowed_exts=EVIDENCE_ALLOWED_EXTS,
            label="assessment task attachment",
        )

    return submit_assessment_attempt(
        db,
        skill_slug=skill_slug,
        candidate=auth.user,
        answers=answers,
        task_submission_text=task_submission_text,
        attachment=validated_attachment,
        storage=storage,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/assessments/attempts/{attempt_id}/attachment", tags=["assessments"])
def get_attempt_attachment(
    attempt_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    content, mime_type, filename = download_attempt_attachment(
        db,
        attempt_id=attempt_id,
        caller=auth.user,
        caller_roles=auth.roles,
        storage=storage,
    )
    safe_name = filename.replace('"', "_")
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
