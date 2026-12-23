"""ProofChain API routes: skills catalog, projects, immutable evidence, integrity check, submit."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.infra.file_validation import EVIDENCE_ALLOWED_EXTS, read_upload_bounded
from app.infra.storage import StorageBackend
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
    require_email_verified,
)
from app.modules.accounts.service import extract_client_ip
from app.modules.identity.router import get_storage
from app.modules.proofchain.schemas import (
    EvidenceVersionResponse,
    IntegrityCheckResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectSummaryResponse,
    ProjectUpdateRequest,
    SkillResponse,
)
from app.modules.proofchain.service import (
    create_project,
    download_evidence_bytes,
    get_project_detail,
    list_active_skills,
    list_own_projects,
    submit_project_for_review,
    update_project,
    upload_evidence_version,
    verify_evidence_integrity,
)

router = APIRouter()


@router.get("/skills", response_model=list[SkillResponse], tags=["skills"])
def get_skills(db: Session = Depends(get_db)) -> list[SkillResponse]:
    return list_active_skills(db)


@router.get("/projects", response_model=list[ProjectSummaryResponse], tags=["proofchain"])
def get_my_projects(
    auth: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> list[ProjectSummaryResponse]:
    return list_own_projects(db, auth.user.id)


@router.post(
    "/projects",
    response_model=ProjectDetailResponse,
    status_code=201,
    tags=["proofchain"],
)
def post_project(
    payload: ProjectCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    return create_project(
        db,
        owner=auth.user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse, tags=["proofchain"])
def get_project(
    project_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    return get_project_detail(
        db,
        project_id=project_id,
        caller=auth.user,
        caller_roles=auth.roles,
    )


@router.patch("/projects/{project_id}", response_model=ProjectDetailResponse, tags=["proofchain"])
def patch_project(
    project_id: uuid.UUID,
    payload: ProjectUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    return update_project(
        db,
        project_id=project_id,
        owner=auth.user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.post(
    "/projects/{project_id}/evidence",
    response_model=EvidenceVersionResponse,
    status_code=201,
    tags=["proofchain"],
)
async def post_evidence_version(
    project_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    change_note: str | None = Form(default=None),
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> EvidenceVersionResponse:
    validated = await read_upload_bounded(
        file,
        max_bytes=get_settings().max_evidence_upload_bytes,
        allowed_exts=EVIDENCE_ALLOWED_EXTS,
        label="evidence",
    )
    return upload_evidence_version(
        db,
        project_id=project_id,
        owner=auth.user,
        upload=validated,
        storage=storage,
        change_note=change_note,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/evidence/{version_id}/download", tags=["proofchain"])
def download_evidence(
    version_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    content, mime_type, filename = download_evidence_bytes(
        db,
        version_id=version_id,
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


@router.post(
    "/evidence/{version_id}/verify-integrity",
    response_model=IntegrityCheckResponse,
    tags=["proofchain"],
)
def post_verify_evidence_integrity(
    version_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> IntegrityCheckResponse:
    return verify_evidence_integrity(
        db,
        version_id=version_id,
        caller=auth.user,
        caller_roles=auth.roles,
        storage=storage,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.post(
    "/projects/{project_id}/submit",
    response_model=ProjectDetailResponse,
    tags=["proofchain"],
)
def post_submit_project(
    project_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    return submit_project_for_review(
        db,
        project_id=project_id,
        owner=auth.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
