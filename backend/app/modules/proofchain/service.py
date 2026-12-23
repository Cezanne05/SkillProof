"""ProofChain service: skills, projects, immutable evidence uploads, integrity checks, submit."""

import hmac
import uuid

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.core.security import utc_now
from app.infra.file_validation import ValidatedUpload
from app.infra.storage import StorageBackend
from app.modules.accounts.models import Role, User, UserRole
from app.modules.audit.service import record_audit_event
from app.modules.proofchain.models import (
    EvidenceVersion,
    MentorAssignment,
    Project,
    ProjectSkill,
    Skill,
)
from app.modules.proofchain.schemas import (
    EvidenceVersionResponse,
    IntegrityCheckResponse,
    MentorAssignmentSummary,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectSummaryResponse,
    ProjectUpdateRequest,
    SkillResponse,
)

HASH_DISCLAIMER = "SHA-256 hash detects file changes after upload and does not prove authorship."
EDITABLE_STATUSES = {"draft", "revision_requested"}


def _to_skill_response(skill: Skill) -> SkillResponse:
    return SkillResponse(
        id=skill.id,
        slug=skill.slug,
        name=skill.name,
        category=skill.category,
        description=skill.description,
    )


def _to_evidence_response(ev: EvidenceVersion) -> EvidenceVersionResponse:
    return EvidenceVersionResponse(
        id=ev.id,
        project_id=ev.project_id,
        version_number=ev.version_number,
        original_filename=ev.original_filename,
        mime_type=ev.mime_type,
        file_size_bytes=ev.file_size_bytes,
        sha256_hash=ev.sha256_hash,
        change_note=ev.change_note,
        uploaded_by=ev.uploaded_by,
        created_at=ev.created_at,
        hash_disclaimer=HASH_DISCLAIMER,
    )


def _load_project_full(db: Session, project_id: uuid.UUID) -> Project | None:
    return db.scalar(
        select(Project)
        .options(
            joinedload(Project.skill_links).joinedload(ProjectSkill.skill),
            joinedload(Project.evidence_versions),
        )
        .where(Project.id == project_id)
    )


def _get_latest_assignment_summary(
    db: Session, project_id: uuid.UUID
) -> MentorAssignmentSummary | None:
    row = db.execute(
        select(MentorAssignment, User.display_name)
        .join(User, User.id == MentorAssignment.mentor_user_id)
        .where(
            MentorAssignment.project_id == project_id,
            MentorAssignment.status.in_(("assigned", "in_review", "completed")),
        )
        .order_by(desc(MentorAssignment.assigned_at))
        .limit(1)
    ).first()
    if row is None:
        return None
    assignment, mentor_display_name = row
    return MentorAssignmentSummary(
        id=assignment.id,
        mentor_user_id=assignment.mentor_user_id,
        mentor_display_name=mentor_display_name,
        status=assignment.status,
        assigned_at=assignment.assigned_at,
    )


def _to_project_detail(db: Session, project: Project) -> ProjectDetailResponse:
    skills = sorted(
        [_to_skill_response(link.skill) for link in project.skill_links],
        key=lambda s: s.name,
    )
    versions = sorted(project.evidence_versions, key=lambda v: v.version_number, reverse=True)
    return ProjectDetailResponse(
        id=project.id,
        candidate_user_id=project.candidate_user_id,
        title=project.title,
        description=project.description,
        individual_contribution=project.individual_contribution,
        repo_url=project.repo_url,
        demo_url=project.demo_url,
        status=project.status,  # type: ignore[arg-type]
        latest_version_number=project.latest_version_number,
        skills=skills,
        submitted_at=project.submitted_at,
        decided_at=project.decided_at,
        updated_at=project.updated_at,
        created_at=project.created_at,
        evidence_versions=[_to_evidence_response(v) for v in versions],
        assignment=_get_latest_assignment_summary(db, project.id),
    )


def _is_assigned_mentor(db: Session, project_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    found = db.scalar(
        select(MentorAssignment.id)
        .where(
            MentorAssignment.project_id == project_id,
            MentorAssignment.mentor_user_id == user_id,
            MentorAssignment.status.in_(("assigned", "in_review", "completed")),
        )
        .limit(1)
    )
    return found is not None


def _can_view_project(
    db: Session, project: Project, caller: User, caller_roles: list[str]
) -> bool:
    if project.candidate_user_id == caller.id:
        return True
    if "admin" in caller_roles:
        return True
    if "mentor" in caller_roles and _is_assigned_mentor(db, project.id, caller.id):
        return True
    return False


def list_active_skills(db: Session) -> list[SkillResponse]:
    rows = db.scalars(
        select(Skill).where(Skill.is_active.is_(True)).order_by(asc(Skill.name))
    ).all()
    return [_to_skill_response(s) for s in rows]


def _resolve_valid_skills(db: Session, skill_ids: list[uuid.UUID]) -> list[Skill]:
    unique_ids = list(dict.fromkeys(skill_ids))
    skills = db.scalars(
        select(Skill).where(Skill.id.in_(unique_ids), Skill.is_active.is_(True))
    ).all()
    if len(skills) != len(unique_ids):
        raise AppError(
            status_code=422,
            code="INVALID_SKILL_IDS",
            message="One or more selected skills do not exist or are inactive.",
        )
    return list(skills)


def list_own_projects(db: Session, user_id: uuid.UUID) -> list[ProjectSummaryResponse]:
    projects = (
        db.scalars(
            select(Project)
            .options(joinedload(Project.skill_links).joinedload(ProjectSkill.skill))
            .where(Project.candidate_user_id == user_id)
            .order_by(desc(Project.created_at))
        )
        .unique()
        .all()
    )
    return [
        ProjectSummaryResponse(
            id=p.id,
            candidate_user_id=p.candidate_user_id,
            title=p.title,
            status=p.status,  # type: ignore[arg-type]
            latest_version_number=p.latest_version_number,
            skills=sorted(
                [_to_skill_response(link.skill) for link in p.skill_links],
                key=lambda s: s.name,
            ),
            submitted_at=p.submitted_at,
            updated_at=p.updated_at,
            created_at=p.created_at,
        )
        for p in projects
    ]


def create_project(
    db: Session,
    *,
    owner: User,
    payload: ProjectCreateRequest,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> ProjectDetailResponse:
    skills = _resolve_valid_skills(db, payload.skill_ids)
    project = Project(
        candidate_user_id=owner.id,
        title=payload.title,
        description=payload.description,
        individual_contribution=payload.individual_contribution,
        repo_url=payload.repo_url,
        demo_url=payload.demo_url,
        status="draft",
        latest_version_number=0,
    )
    db.add(project)
    db.flush()

    for skill in skills:
        db.add(ProjectSkill(project_id=project.id, skill_id=skill.id))

    record_audit_event(
        db,
        action="project.created",
        entity_type="project",
        entity_id=project.id,
        actor_user_id=owner.id,
        actor_role_snapshot="candidate",
        metadata={"skill_slugs": sorted(s.slug for s in skills)},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    hydrated = _load_project_full(db, project.id)
    assert hydrated is not None
    return _to_project_detail(db, hydrated)


def get_project_detail(
    db: Session,
    *,
    project_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
) -> ProjectDetailResponse:
    project = _load_project_full(db, project_id)
    if project is None or not _can_view_project(db, project, caller, caller_roles):
        raise AppError(status_code=404, code="NOT_FOUND", message="Project not found.")
    return _to_project_detail(db, project)


def update_project(
    db: Session,
    *,
    project_id: uuid.UUID,
    owner: User,
    payload: ProjectUpdateRequest,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> ProjectDetailResponse:
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None or project.candidate_user_id != owner.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Project not found.")
    if project.status not in EDITABLE_STATUSES:
        raise AppError(
            status_code=409,
            code="PROJECT_NOT_EDITABLE",
            message=(
                f"Projects in '{project.status}' state cannot be edited. "
                "Wait for mentor feedback or revision request."
            ),
        )

    data = payload.model_dump(exclude_unset=True)
    for field in ("title", "description", "individual_contribution"):
        if field in data and data[field] is not None:
            cleaned = data[field].strip()
            if not cleaned:
                raise AppError(
                    status_code=422,
                    code="VALIDATION_ERROR",
                    message=f"{field} cannot be blank.",
                )
            setattr(project, field, cleaned)
    for field in ("repo_url", "demo_url"):
        if field in data:
            setattr(project, field, data[field])

    if "skill_ids" in data and data["skill_ids"] is not None:
        skills = _resolve_valid_skills(db, data["skill_ids"])
        db.query(ProjectSkill).filter(ProjectSkill.project_id == project.id).delete()
        for skill in skills:
            db.add(ProjectSkill(project_id=project.id, skill_id=skill.id))

    record_audit_event(
        db,
        action="project.updated",
        entity_type="project",
        entity_id=project.id,
        actor_user_id=owner.id,
        metadata={"updated_fields": sorted(data.keys())},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    hydrated = _load_project_full(db, project.id)
    assert hydrated is not None
    return _to_project_detail(db, hydrated)


def upload_evidence_version(
    db: Session,
    *,
    project_id: uuid.UUID,
    owner: User,
    upload: ValidatedUpload,
    storage: StorageBackend,
    change_note: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> EvidenceVersionResponse:
    # Lock project row to serialize sequential version numbering safely.
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None or project.candidate_user_id != owner.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Project not found.")
    if project.status not in EDITABLE_STATUSES:
        raise AppError(
            status_code=409,
            code="PROJECT_LOCKED",
            message=(
                f"Cannot upload evidence while project status is '{project.status}'. "
                "Uploads are permitted in draft or revision_requested states."
            ),
        )

    storage_key, sha256_hex = storage.put_bytes(
        namespace="evidence",
        data=upload.data,
        suffix=upload.extension,
    )
    try:
        current_max = int(
            db.scalar(
                select(func.coalesce(func.max(EvidenceVersion.version_number), 0)).where(
                    EvidenceVersion.project_id == project.id
                )
            )
            or 0
        )
        next_version = current_max + 1
        note = (change_note or "").strip()[:500] or None

        ev = EvidenceVersion(
            project_id=project.id,
            version_number=next_version,
            storage_key=storage_key,
            original_filename=upload.original_filename,
            mime_type=upload.mime_type,
            file_size_bytes=len(upload.data),
            sha256_hash=sha256_hex,
            change_note=note,
            uploaded_by=owner.id,
        )
        db.add(ev)
        project.latest_version_number = next_version
        db.flush()

        record_audit_event(
            db,
            action="evidence.uploaded",
            entity_type="evidence_version",
            entity_id=ev.id,
            actor_user_id=owner.id,
            metadata={
                "project_id": str(project.id),
                "version_number": next_version,
                "size_bytes": len(upload.data),
                "sha256_hash": sha256_hex,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(ev)
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise

    return _to_evidence_response(ev)


def _is_shared_with_recruiter(
    db: Session, evidence_version_id: uuid.UUID, recruiter_user_id: uuid.UUID
) -> bool:
    from app.modules.jobs.models import Application, ApplicationEvidenceShare, Job

    found = db.scalar(
        select(ApplicationEvidenceShare.id)
        .join(Application, Application.id == ApplicationEvidenceShare.application_id)
        .join(Job, Job.id == Application.job_id)
        .where(
            ApplicationEvidenceShare.evidence_version_id == evidence_version_id,
            Job.recruiter_user_id == recruiter_user_id,
        )
        .limit(1)
    )
    return found is not None


def _get_authorized_evidence(
    db: Session,
    *,
    version_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
    allow_shared_recruiter: bool = False,
) -> EvidenceVersion:
    ev = db.get(EvidenceVersion, version_id)
    if ev is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Evidence version not found.")
    project = db.get(Project, ev.project_id)
    if project is not None and _can_view_project(db, project, caller, caller_roles):
        return ev
    if (
        allow_shared_recruiter
        and "recruiter" in caller_roles
        and caller.recruiter_approval_status == "approved"
        and _is_shared_with_recruiter(db, ev.id, caller.id)
    ):
        return ev
    raise AppError(status_code=404, code="NOT_FOUND", message="Evidence version not found.")


def download_evidence_bytes(
    db: Session,
    *,
    version_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
    storage: StorageBackend,
) -> tuple[bytes, str, str]:
    ev = _get_authorized_evidence(
        db,
        version_id=version_id,
        caller=caller,
        caller_roles=caller_roles,
        allow_shared_recruiter=True,
    )
    try:
        content = storage.read_bytes(ev.storage_key)
    except FileNotFoundError as exc:
        raise AppError(
            status_code=404,
            code="FILE_NOT_FOUND",
            message="Stored evidence file could not be found.",
        ) from exc
    return content, ev.mime_type, ev.original_filename


def verify_evidence_integrity(
    db: Session,
    *,
    version_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
    storage: StorageBackend,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> IntegrityCheckResponse:
    ev = _get_authorized_evidence(
        db, version_id=version_id, caller=caller, caller_roles=caller_roles
    )
    try:
        computed = storage.compute_sha256(ev.storage_key)
        file_missing = False
        matches = hmac.compare_digest(computed, ev.sha256_hash)
    except FileNotFoundError:
        computed = None
        file_missing = True
        matches = False

    record_audit_event(
        db,
        action="evidence.integrity_checked",
        entity_type="evidence_version",
        entity_id=ev.id,
        actor_user_id=caller.id,
        metadata={"matches": matches, "file_missing": file_missing},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()

    return IntegrityCheckResponse(
        version_id=ev.id,
        version_number=ev.version_number,
        matches=matches,
        file_missing=file_missing,
        expected_sha256=ev.sha256_hash,
        computed_sha256=computed,
        checked_at=utc_now(),
        disclaimer=HASH_DISCLAIMER,
    )


def _pick_mentor_user_id(db: Session) -> uuid.UUID | None:
    """Pick active mentor with the fewest active assignments (deterministic tie-break)."""
    active_load = (
        select(func.count(MentorAssignment.id))
        .where(
            MentorAssignment.mentor_user_id == User.id,
            MentorAssignment.status.in_(("assigned", "in_review")),
        )
        .correlate(User)
        .scalar_subquery()
    )
    return db.scalar(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "mentor", User.is_active.is_(True))
        .order_by(asc(active_load), asc(User.created_at))
        .limit(1)
    )


def submit_project_for_review(
    db: Session,
    *,
    project_id: uuid.UUID,
    owner: User,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> ProjectDetailResponse:
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None or project.candidate_user_id != owner.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Project not found.")
    if project.status not in EDITABLE_STATUSES:
        raise AppError(
            status_code=409,
            code="PROJECT_ALREADY_SUBMITTED",
            message=f"Project cannot be submitted from status '{project.status}'.",
        )

    evidence_count = int(
        db.scalar(
            select(func.count(EvidenceVersion.id)).where(
                EvidenceVersion.project_id == project.id
            )
        )
        or 0
    )
    if evidence_count < 1:
        raise AppError(
            status_code=409,
            code="EVIDENCE_REQUIRED",
            message="Upload at least one evidence version before submitting for mentor review.",
        )

    skill_count = int(
        db.scalar(
            select(func.count(ProjectSkill.skill_id)).where(
                ProjectSkill.project_id == project.id
            )
        )
        or 0
    )
    if skill_count < 1:
        raise AppError(
            status_code=409,
            code="SKILLS_REQUIRED",
            message="Tag at least one skill before submitting for mentor review.",
        )

    now = utc_now()
    project.status = "submitted"
    project.submitted_at = now

    existing_active = db.scalar(
        select(MentorAssignment)
        .where(
            MentorAssignment.project_id == project.id,
            MentorAssignment.status.in_(("assigned", "in_review")),
        )
        .limit(1)
    )
    assigned_mentor_id: uuid.UUID | None = None
    if existing_active is not None:
        existing_active.status = "assigned"
        assigned_mentor_id = existing_active.mentor_user_id
    else:
        mentor_id = _pick_mentor_user_id(db)
        if mentor_id is not None:
            db.add(
                MentorAssignment(
                    project_id=project.id,
                    mentor_user_id=mentor_id,
                    status="assigned",
                    assigned_at=now,
                )
            )
            assigned_mentor_id = mentor_id

    record_audit_event(
        db,
        action="project.submitted",
        entity_type="project",
        entity_id=project.id,
        actor_user_id=owner.id,
        metadata={
            "latest_version_number": project.latest_version_number,
            "assigned_mentor_user_id": str(assigned_mentor_id) if assigned_mentor_id else None,
        },
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    hydrated = _load_project_full(db, project.id)
    assert hydrated is not None
    return _to_project_detail(db, hydrated)
