"""Jobs, matching, gap reports, applications, and recruiter scoping service & router."""

import uuid
from dataclasses import asdict
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import utc_now
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    require_approved_recruiter,
    require_csrf,
    require_email_verified,
    require_roles,
)
from app.modules.accounts.models import Role, User, UserRole
from app.modules.accounts.service import extract_client_ip
from app.modules.assessments.models import CandidateSkill
from app.modules.audit.service import record_audit_event
from app.modules.credentials.models import Credential
from app.modules.identity.service import get_latest_identity_status
from app.modules.jobs.matching import (
    CandidateSkillInput,
    SkillRequirementInput,
    compute_match_and_gaps,
)
from app.modules.jobs.models import (
    Application,
    ApplicationEvidenceShare,
    Job,
    JobSkillRequirement,
)
from app.modules.proofchain.models import EvidenceVersion, Project, Skill

router = APIRouter()


class JobRequirementPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill_id: uuid.UUID
    required_score: Decimal = Field(gt=0, le=100)
    importance_weight: Decimal = Field(gt=0, le=100)


class JobCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=160)
    company_name: str = Field(min_length=2, max_length=160)
    location: str = Field(min_length=2, max_length=120)
    employment_type: str = Field(default="Full-time", min_length=2, max_length=40)
    description: str = Field(min_length=10, max_length=5000)
    requirements: list[JobRequirementPayload] = Field(min_length=1, max_length=12)


class ApplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cover_note: str | None = Field(default=None, max_length=2000)
    shared_evidence_version_ids: list[uuid.UUID] = Field(default_factory=list)
    shared_credential_ids: list[uuid.UUID] = Field(default_factory=list)


class ApplicationStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["under_review", "shortlisted", "interview", "offered", "rejected"]
    recruiter_notes: str | None = Field(default=None, max_length=2000)


class RecruiterDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected", "suspended"]


def _serialize_job(db: Session, job: Job) -> dict[str, Any]:
    reqs = sorted(job.requirements, key=lambda r: str(r.skill_id))
    skill_ids = [r.skill_id for r in reqs]
    skills = (
        {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_(skill_ids))).all()}
        if skill_ids
        else {}
    )
    req_out = []
    for r in reqs:
        s = skills.get(r.skill_id)
        if s is None:
            continue
        req_out.append(
            {
                "id": str(r.id),
                "skill_id": str(s.id),
                "skill_slug": s.slug,
                "skill_name": s.name,
                "required_score": float(r.required_score),
                "importance_weight": float(r.importance_weight),
            }
        )
    req_out.sort(key=lambda x: x["skill_name"])
    return {
        "id": str(job.id),
        "recruiter_user_id": str(job.recruiter_user_id),
        "title": job.title,
        "company_name": job.company_name,
        "location": job.location,
        "employment_type": job.employment_type,
        "description": job.description,
        "status": job.status,
        "published_at": job.published_at.isoformat() if job.published_at else None,
        "created_at": job.created_at.isoformat(),
        "requirements": req_out,
    }


def _compute_job_gap_report(db: Session, job: Job, candidate_user_id: uuid.UUID) -> dict[str, Any]:
    reqs = job.requirements
    skill_ids = [r.skill_id for r in reqs]
    skills = (
        {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_(skill_ids))).all()}
        if skill_ids
        else {}
    )
    cs_map = {
        str(cs.skill_id): CandidateSkillInput(
            score=cs.score,
            coverage_pct=cs.coverage_pct,
            verification_status=cs.verification_status,
        )
        for cs in db.scalars(
            select(CandidateSkill).where(CandidateSkill.user_id == candidate_user_id)
        ).all()
    }
    req_inputs = [
        SkillRequirementInput(
            skill_id=str(r.skill_id),
            skill_slug=skills[r.skill_id].slug,
            skill_name=skills[r.skill_id].name,
            required_score=r.required_score,
            importance_weight=r.importance_weight,
        )
        for r in reqs
        if r.skill_id in skills
    ]
    req_inputs.sort(key=lambda x: x.skill_name)
    report = compute_match_and_gaps(req_inputs, cs_map)
    return {
        "job_id": str(job.id),
        "job_title": job.title,
        "company_name": job.company_name,
        "advisory_only": True,
        "auto_reject": False,
        "formula": "sum(weight * min(score / required, 1)) / sum(weight)",
        "match_pct": report.match_pct,
        "total_weight": report.total_weight,
        "rows": [asdict(row) for row in report.rows],
    }


@router.get("/jobs", tags=["jobs"])
def list_published_jobs(
    request: Request,
    db: Session = Depends(get_db),
) -> list[dict]:
    jobs = (
        db.scalars(
            select(Job)
            .options(joinedload(Job.requirements))
            .where(Job.status == "published")
            .order_by(desc(Job.published_at), desc(Job.created_at))
        )
        .unique()
        .all()
    )
    # Optionally enrich with advisory match summary if caller has a valid session.
    caller_id: uuid.UUID | None = None
    try:
        auth = get_current_auth(request, db)
        if "candidate" in auth.roles:
            caller_id = auth.user.id
    except AppError:
        caller_id = None

    out: list[dict[str, Any]] = []
    for job in jobs:
        data = _serialize_job(db, job)
        if caller_id is not None:
            gap = _compute_job_gap_report(db, job, caller_id)
            data["advisory_match_pct"] = gap["match_pct"]
            data["verified_count"] = sum(
                1 for r in gap["rows"] if r["verification_status"] == "verified"
            )
            data["unverified_count"] = sum(
                1 for r in gap["rows"] if r["verification_status"] != "verified"
            )
        out.append(data)
    return out


@router.get("/jobs/{job_id}", tags=["jobs"])
def get_job_detail(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    job = db.scalar(
        select(Job).options(joinedload(Job.requirements)).where(Job.id == job_id)
    )
    if job is None or job.status != "published":
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
    return _serialize_job(db, job)


@router.get("/jobs/{job_id}/gap-report", tags=["jobs"])
def get_gap_report(
    job_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict:
    job = db.scalar(
        select(Job).options(joinedload(Job.requirements)).where(Job.id == job_id)
    )
    if job is None or job.status != "published":
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
    return _compute_job_gap_report(db, job, auth.user.id)


@router.get("/applications/shareable-items", tags=["applications"])
def get_shareable_items(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, list[dict]]:
    ev_rows = db.execute(
        select(EvidenceVersion, Project)
        .join(Project, Project.id == EvidenceVersion.project_id)
        .where(Project.candidate_user_id == auth.user.id)
        .order_by(desc(EvidenceVersion.created_at))
    ).all()
    cred_rows = db.execute(
        select(Credential, Skill)
        .join(Skill, Skill.id == Credential.skill_id)
        .where(Credential.candidate_user_id == auth.user.id, Credential.status == "active")
        .order_by(desc(Credential.issued_at))
    ).all()
    return {
        "evidence_versions": [
            {
                "id": str(ev.id),
                "project_title": proj.title,
                "version_number": ev.version_number,
                "original_filename": ev.original_filename,
            }
            for ev, proj in ev_rows
        ],
        "credentials": [
            {
                "id": str(c.id),
                "public_token": c.public_token,
                "skill_name": s.name,
                "score": c.payload_json.get("score"),
            }
            for c, s in cred_rows
        ],
    }


@router.post("/jobs/{job_id}/applications", status_code=201, tags=["applications"])
def apply_to_job(
    job_id: uuid.UUID,
    payload: ApplyRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> dict:
    # [OPEN-04] Identity review must be approved before applying to jobs.
    if get_latest_identity_status(db, auth.user.id) != "approved":
        raise AppError(
            status_code=403,
            code="IDENTITY_APPROVAL_REQUIRED",
            message="Approved identity review is required before submitting job applications.",
        )

    job = db.scalar(
        select(Job).options(joinedload(Job.requirements)).where(Job.id == job_id)
    )
    if job is None or job.status != "published":
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")

    # Verify candidate owns every evidence version and credential they choose to share.
    unique_ev_ids = list(dict.fromkeys(payload.shared_evidence_version_ids))
    if unique_ev_ids:
        owned_ev = set(
            db.scalars(
                select(EvidenceVersion.id)
                .join(Project, Project.id == EvidenceVersion.project_id)
                .where(
                    EvidenceVersion.id.in_(unique_ev_ids),
                    Project.candidate_user_id == auth.user.id,
                )
            ).all()
        )
        if owned_ev != set(unique_ev_ids):
            raise AppError(
                status_code=403,
                code="INVALID_SHARED_EVIDENCE",
                message="You can only share evidence versions that you own.",
            )

    unique_cred_ids = list(dict.fromkeys(payload.shared_credential_ids))
    if unique_cred_ids:
        owned_creds = set(
            db.scalars(
                select(Credential.id).where(
                    Credential.id.in_(unique_cred_ids),
                    Credential.candidate_user_id == auth.user.id,
                )
            ).all()
        )
        if owned_creds != set(unique_cred_ids):
            raise AppError(
                status_code=403,
                code="INVALID_SHARED_CREDENTIAL",
                message="You can only share credentials that you own.",
            )

    # Candidates may apply even with gaps; matching is strictly advisory.
    match_snapshot = _compute_job_gap_report(db, job, auth.user.id)
    app_row = Application(
        job_id=job.id,
        candidate_user_id=auth.user.id,
        cover_note=(payload.cover_note or "").strip() or None,
        match_snapshot_json=match_snapshot,
        status="submitted",
    )
    db.add(app_row)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=409,
            code="DUPLICATE_APPLICATION",
            message="You have already applied to this job.",
        ) from exc

    now = utc_now()
    for ev_id in unique_ev_ids:
        db.add(
            ApplicationEvidenceShare(
                application_id=app_row.id, evidence_version_id=ev_id, shared_at=now
            )
        )
    for cred_id in unique_cred_ids:
        db.add(
            ApplicationEvidenceShare(
                application_id=app_row.id, credential_id=cred_id, shared_at=now
            )
        )
    record_audit_event(
        db,
        action="application.submitted",
        entity_type="application",
        entity_id=app_row.id,
        actor_user_id=auth.user.id,
        metadata={
            "job_id": str(job.id),
            "shared_evidence_count": len(unique_ev_ids),
            "shared_credential_count": len(unique_cred_ids),
            "advisory_match_pct": match_snapshot["match_pct"],
        },
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(app_row)
    return {
        "id": str(app_row.id),
        "job_id": str(app_row.job_id),
        "status": app_row.status,
        "advisory_match_pct": match_snapshot["match_pct"],
        "submitted_at": app_row.submitted_at.isoformat(),
    }


@router.get("/applications/me", tags=["applications"])
def list_my_applications(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.execute(
        select(Application, Job)
        .join(Job, Job.id == Application.job_id)
        .options(joinedload(Application.shares))
        .where(Application.candidate_user_id == auth.user.id)
        .order_by(desc(Application.submitted_at))
    ).unique().all()
    return [
        {
            "id": str(app_row.id),
            "job_id": str(job.id),
            "job_title": job.title,
            "company_name": job.company_name,
            "status": app_row.status,
            "advisory_match_pct": app_row.match_snapshot_json.get("match_pct"),
            "shared_evidence_count": sum(1 for s in app_row.shares if s.evidence_version_id),
            "shared_credential_count": sum(1 for s in app_row.shares if s.credential_id),
            "submitted_at": app_row.submitted_at.isoformat(),
        }
        for app_row, job in rows
    ]


@router.post("/applications/{application_id}/withdraw", tags=["applications"])
def withdraw_application(
    application_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    app_row = db.get(Application, application_id)
    if app_row is None or app_row.candidate_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Application not found.")
    app_row.status = "withdrawn"
    record_audit_event(
        db,
        action="application.withdrawn",
        entity_type="application",
        entity_id=app_row.id,
        actor_user_id=auth.user.id,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"id": str(app_row.id), "status": app_row.status}


@router.get("/recruiter/jobs", tags=["recruiter"])
def list_recruiter_jobs(
    auth: AuthContext = Depends(require_approved_recruiter),
    db: Session = Depends(get_db),
) -> list[dict]:
    jobs = (
        db.scalars(
            select(Job)
            .options(joinedload(Job.requirements))
            .where(Job.recruiter_user_id == auth.user.id)
            .order_by(desc(Job.created_at))
        )
        .unique()
        .all()
    )
    return [_serialize_job(db, j) for j in jobs]


@router.post("/recruiter/jobs", status_code=201, tags=["recruiter"])
def create_recruiter_job(
    payload: JobCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _rec: AuthContext = Depends(require_approved_recruiter),
    db: Session = Depends(get_db),
) -> dict:
    req_skill_ids = [r.skill_id for r in payload.requirements]
    if len(req_skill_ids) != len(set(req_skill_ids)):
        raise AppError(
            status_code=422,
            code="DUPLICATE_SKILL_REQUIREMENT",
            message="Each skill can only appear once per job.",
        )
    valid_skills = set(db.scalars(select(Skill.id).where(Skill.id.in_(req_skill_ids))).all())
    if valid_skills != set(req_skill_ids):
        raise AppError(status_code=422, code="INVALID_SKILL_IDS", message="Invalid skill IDs.")

    job = Job(
        recruiter_user_id=auth.user.id,
        title=payload.title.strip(),
        company_name=payload.company_name.strip(),
        location=payload.location.strip(),
        employment_type=payload.employment_type.strip(),
        description=payload.description.strip(),
        status="draft",
    )
    db.add(job)
    db.flush()
    for r in payload.requirements:
        db.add(
            JobSkillRequirement(
                job_id=job.id,
                skill_id=r.skill_id,
                required_score=r.required_score,
                importance_weight=r.importance_weight,
            )
        )
    record_audit_event(
        db,
        action="job.created",
        entity_type="job",
        entity_id=job.id,
        actor_user_id=auth.user.id,
        actor_role_snapshot="recruiter",
        metadata={"title": job.title},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    hydrated = db.scalar(select(Job).options(joinedload(Job.requirements)).where(Job.id == job.id))
    assert hydrated is not None
    return _serialize_job(db, hydrated)


@router.post("/recruiter/jobs/{job_id}/publish", tags=["recruiter"])
def publish_recruiter_job(
    job_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _rec: AuthContext = Depends(require_approved_recruiter),
    db: Session = Depends(get_db),
) -> dict:
    job = db.scalar(select(Job).options(joinedload(Job.requirements)).where(Job.id == job_id))
    if job is None or job.recruiter_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
    if not job.requirements:
        raise AppError(
            status_code=409,
            code="REQUIREMENTS_REQUIRED",
            message="Add at least one skill requirement before publishing.",
        )
    job.status = "published"
    job.published_at = utc_now()
    record_audit_event(
        db,
        action="job.published",
        entity_type="job",
        entity_id=job.id,
        actor_user_id=auth.user.id,
        actor_role_snapshot="recruiter",
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _serialize_job(db, job)


@router.get("/recruiter/jobs/{job_id}/applicants", tags=["recruiter"])
def list_job_applicants(
    job_id: uuid.UUID,
    auth: AuthContext = Depends(require_approved_recruiter),
    db: Session = Depends(get_db),
) -> list[dict]:
    job = db.get(Job, job_id)
    if job is None or job.recruiter_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")

    rows = db.execute(
        select(Application, User)
        .join(User, User.id == Application.candidate_user_id)
        .options(joinedload(Application.shares))
        .where(Application.job_id == job.id)
        .order_by(desc(Application.submitted_at))
    ).unique().all()

    out: list[dict[str, Any]] = []
    for app_row, cand in rows:
        shared_ev_ids = [s.evidence_version_id for s in app_row.shares if s.evidence_version_id]
        shared_cred_ids = [s.credential_id for s in app_row.shares if s.credential_id]
        shared_evidence = (
            [
                {
                    "id": str(ev.id),
                    "version_number": ev.version_number,
                    "original_filename": ev.original_filename,
                    "sha256_hash": ev.sha256_hash,
                }
                for ev in db.scalars(
                    select(EvidenceVersion).where(EvidenceVersion.id.in_(shared_ev_ids))
                ).all()
            ]
            if shared_ev_ids
            else []
        )
        shared_credentials = (
            [
                {
                    "id": str(c.id),
                    "public_token": c.public_token,
                    "skill_name": c.payload_json.get("skill_name"),
                    "status": c.status,
                }
                for c in db.scalars(
                    select(Credential).where(Credential.id.in_(shared_cred_ids))
                ).all()
            ]
            if shared_cred_ids
            else []
        )
        # Never expose identity documents or unshared project files to recruiters.
        out.append(
            {
                "application_id": str(app_row.id),
                "candidate_display_name": cand.display_name,
                "identity_review_status": get_latest_identity_status(db, cand.id),
                "status": app_row.status,
                "cover_note": app_row.cover_note,
                "recruiter_notes": app_row.recruiter_notes,
                "match_snapshot": app_row.match_snapshot_json,
                "shared_evidence": shared_evidence,
                "shared_credentials": shared_credentials,
                "submitted_at": app_row.submitted_at.isoformat(),
            }
        )
    return out


@router.patch("/recruiter/applications/{application_id}/status", tags=["recruiter"])
def update_application_status(
    application_id: uuid.UUID,
    payload: ApplicationStatusUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _rec: AuthContext = Depends(require_approved_recruiter),
    db: Session = Depends(get_db),
) -> dict:
    row = db.execute(
        select(Application, Job)
        .join(Job, Job.id == Application.job_id)
        .where(Application.id == application_id)
    ).first()
    if row is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Application not found.")
    app_row, job = row
    if job.recruiter_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Application not found.")
    app_row.status = payload.status
    if payload.recruiter_notes is not None:
        app_row.recruiter_notes = payload.recruiter_notes.strip() or None
    record_audit_event(
        db,
        action="application.status_updated",
        entity_type="application",
        entity_id=app_row.id,
        actor_user_id=auth.user.id,
        actor_role_snapshot="recruiter",
        metadata={"status": payload.status},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"id": str(app_row.id), "status": app_row.status}


@router.get("/admin/recruiters", tags=["admin"])
def admin_list_recruiters(
    status: str | None = Query(default=None),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "recruiter")
        .order_by(desc(User.created_at))
    )
    if status and status != "all":
        stmt = stmt.where(User.recruiter_approval_status == status)
    users = db.scalars(stmt).all()
    return [
        {
            "user_id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "display_name": u.display_name,
            "email_verified": u.email_verified_at is not None,
            "recruiter_approval_status": u.recruiter_approval_status,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.post("/admin/recruiters/{user_id}/decide", tags=["admin"])
def admin_decide_recruiter(
    user_id: uuid.UUID,
    payload: RecruiterDecisionRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    user = db.scalar(
        select(User).options(joinedload(User.user_roles).joinedload(UserRole.role)).where(User.id == user_id)
    )
    if user is None or not any(ur.role.code == "recruiter" for ur in user.user_roles):
        raise AppError(status_code=404, code="NOT_FOUND", message="Recruiter account not found.")
    user.recruiter_approval_status = payload.decision
    user.recruiter_approved_by = auth.user.id
    user.recruiter_approved_at = utc_now()
    record_audit_event(
        db,
        action=f"recruiter.{payload.decision}",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=auth.user.id,
        actor_role_snapshot="admin",
        metadata={"decision": payload.decision},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {
        "user_id": str(user.id),
        "recruiter_approval_status": user.recruiter_approval_status,
    }
