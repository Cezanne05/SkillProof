"""Assessments & scoring configuration service."""

import uuid
from decimal import Decimal

from sqlalchemy import asc, desc, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import utc_now
from app.infra.file_validation import ValidatedUpload
from app.infra.storage import StorageBackend
from app.modules.accounts.models import User
from app.modules.assessments.models import (
    Assessment,
    AssessmentAttempt,
    CandidateSkill,
    ScoringConfigVersion,
)
from app.modules.assessments.schemas import (
    AssessmentAttemptResponse,
    AssessmentDetailResponse,
    AssessmentOptionPublic,
    AssessmentQuestionPublic,
    AssessmentSummaryResponse,
    ScoringConfigCreateRequest,
    ScoringConfigResponse,
)
from app.modules.assessments.scoring import ScoringConfigValues, compute_mcq_score
from app.modules.audit.service import record_audit_event
from app.modules.proofchain.models import MentorAssignment, Skill
from app.modules.proofchain.service import _pick_mentor_user_id


def to_config_response(cfg: ScoringConfigVersion) -> ScoringConfigResponse:
    return ScoringConfigResponse(
        id=cfg.id,
        version_number=cfg.version_number,
        practical_assessment_weight=float(cfg.practical_assessment_weight),
        project_quality_weight=float(cfg.project_quality_weight),
        project_defence_weight=float(cfg.project_defence_weight),
        individual_contribution_weight=float(cfg.individual_contribution_weight),
        mentor_evaluation_weight=float(cfg.mentor_evaluation_weight),
        min_verified_coverage_pct=float(cfg.min_verified_coverage_pct),
        min_teaching_score=float(cfg.min_teaching_score),
        is_active=cfg.is_active,
        created_at=cfg.created_at,
    )


def get_active_scoring_config(db: Session) -> ScoringConfigVersion:
    cfg = db.scalar(
        select(ScoringConfigVersion).where(ScoringConfigVersion.is_active.is_(True)).limit(1)
    )
    if cfg is None:
        raise AppError(
            status_code=500,
            code="SCORING_CONFIG_MISSING",
            message="No active scoring configuration found. Run seed command.",
        )
    return cfg


def to_scoring_values(cfg: ScoringConfigVersion) -> ScoringConfigValues:
    return ScoringConfigValues(
        weights=cfg.weights_map(),
        min_verified_coverage_pct=cfg.min_verified_coverage_pct,
        min_teaching_score=cfg.min_teaching_score,
    )


def list_scoring_configs(db: Session) -> list[ScoringConfigResponse]:
    rows = db.scalars(
        select(ScoringConfigVersion).order_by(desc(ScoringConfigVersion.version_number))
    ).all()
    return [to_config_response(r) for r in rows]


def create_scoring_config_version(
    db: Session,
    *,
    payload: ScoringConfigCreateRequest,
    admin_user: User,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> ScoringConfigResponse:
    max_ver = int(db.scalar(select(func.coalesce(func.max(ScoringConfigVersion.version_number), 0))) or 0)
    db.execute(
        update(ScoringConfigVersion)
        .where(ScoringConfigVersion.is_active.is_(True))
        .values(is_active=False)
    )
    db.flush()
    cfg = ScoringConfigVersion(
        version_number=max_ver + 1,
        practical_assessment_weight=Decimal(payload.practical_assessment_weight).quantize(
            Decimal("0.01")
        ),
        project_quality_weight=Decimal(payload.project_quality_weight).quantize(Decimal("0.01")),
        project_defence_weight=Decimal(payload.project_defence_weight).quantize(Decimal("0.01")),
        individual_contribution_weight=Decimal(payload.individual_contribution_weight).quantize(
            Decimal("0.01")
        ),
        mentor_evaluation_weight=Decimal(payload.mentor_evaluation_weight).quantize(
            Decimal("0.01")
        ),
        min_verified_coverage_pct=Decimal(payload.min_verified_coverage_pct).quantize(
            Decimal("0.01")
        ),
        min_teaching_score=Decimal(payload.min_teaching_score).quantize(Decimal("0.01")),
        is_active=True,
        created_by=admin_user.id,
    )
    db.add(cfg)
    db.flush()
    record_audit_event(
        db,
        action="scoring_config.created",
        entity_type="scoring_config_version",
        entity_id=cfg.id,
        actor_user_id=admin_user.id,
        actor_role_snapshot="admin",
        metadata={"version_number": cfg.version_number},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(cfg)
    return to_config_response(cfg)


def count_verified_skills(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count(CandidateSkill.id)).where(
                CandidateSkill.user_id == user_id,
                CandidateSkill.verification_status == "verified",
            )
        )
        or 0
    )


def list_assessments_for_candidate(
    db: Session, user_id: uuid.UUID
) -> list[AssessmentSummaryResponse]:
    rows = db.execute(
        select(Assessment, Skill)
        .join(Skill, Skill.id == Assessment.skill_id)
        .where(Assessment.is_active.is_(True), Skill.is_active.is_(True))
        .order_by(asc(Skill.name), desc(Assessment.version_number))
    ).all()
    snapshots = {
        cs.skill_id: cs
        for cs in db.scalars(
            select(CandidateSkill).where(CandidateSkill.user_id == user_id)
        ).all()
    }
    seen_skills: set[uuid.UUID] = set()
    items: list[AssessmentSummaryResponse] = []
    for assessment, skill in rows:
        if skill.id in seen_skills:
            continue
        seen_skills.add(skill.id)
        cs = snapshots.get(skill.id)
        items.append(
            AssessmentSummaryResponse(
                id=assessment.id,
                skill_id=skill.id,
                skill_slug=skill.slug,
                skill_name=skill.name,
                skill_category=skill.category,
                version_number=assessment.version_number,
                title=assessment.title,
                question_count=len(assessment.questions_json or []),
                current_score=float(cs.score) if cs and cs.score is not None else None,
                current_coverage_pct=float(cs.coverage_pct) if cs else 0.0,
                current_verification_status=(
                    cs.verification_status if cs else "unverified"  # type: ignore[arg-type]
                ),
            )
        )
    return items


def get_assessment_public(db: Session, skill_slug: str) -> AssessmentDetailResponse:
    row = db.execute(
        select(Assessment, Skill)
        .join(Skill, Skill.id == Assessment.skill_id)
        .where(Skill.slug == skill_slug, Assessment.is_active.is_(True))
        .order_by(desc(Assessment.version_number))
        .limit(1)
    ).first()
    if row is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Assessment not found.")
    assessment, skill = row
    # Never expose answer keys ('correct_option_id') to candidates.
    public_questions = [
        AssessmentQuestionPublic(
            id=str(q["id"]),
            prompt=str(q["prompt"]),
            options=[
                AssessmentOptionPublic(id=str(opt["id"]), text=str(opt["text"]))
                for opt in q.get("options", [])
            ],
        )
        for q in (assessment.questions_json or [])
    ]
    return AssessmentDetailResponse(
        id=assessment.id,
        skill_id=skill.id,
        skill_slug=skill.slug,
        skill_name=skill.name,
        version_number=assessment.version_number,
        title=assessment.title,
        instructions=assessment.instructions,
        questions=public_questions,
        task_prompt=assessment.task_prompt,
    )


def _to_attempt_response(attempt: AssessmentAttempt, skill: Skill) -> AssessmentAttemptResponse:
    return AssessmentAttemptResponse(
        id=attempt.id,
        assessment_id=attempt.assessment_id,
        skill_id=skill.id,
        skill_slug=skill.slug,
        skill_name=skill.name,
        status=attempt.status,  # type: ignore[arg-type]
        mcq_score=float(attempt.mcq_score) if attempt.mcq_score is not None else None,
        mentor_task_score=(
            float(attempt.mentor_task_score) if attempt.mentor_task_score is not None else None
        ),
        task_submission_text=attempt.task_submission_text,
        task_attachment_name=attempt.task_attachment_name,
        submitted_at=attempt.submitted_at,
        graded_at=attempt.graded_at,
    )


def submit_assessment_attempt(
    db: Session,
    *,
    skill_slug: str,
    candidate: User,
    answers: dict[str, str],
    task_submission_text: str,
    attachment: ValidatedUpload | None = None,
    storage: StorageBackend | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> AssessmentAttemptResponse:
    row = db.execute(
        select(Assessment, Skill)
        .join(Skill, Skill.id == Assessment.skill_id)
        .where(Skill.slug == skill_slug, Assessment.is_active.is_(True))
        .order_by(desc(Assessment.version_number))
        .limit(1)
    ).first()
    if row is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Assessment not found.")
    assessment, skill = row

    cleaned_task = task_submission_text.strip()
    if len(cleaned_task) < 20:
        raise AppError(
            status_code=422,
            code="TASK_SUBMISSION_TOO_SHORT",
            message="Provide a written task submission of at least 20 characters.",
        )

    mcq_score = compute_mcq_score(assessment.questions_json or [], answers)
    storage_key: str | None = None
    attachment_sha: str | None = None
    attachment_name: str | None = None
    attachment_mime: str | None = None
    if attachment is not None and storage is not None:
        storage_key, attachment_sha = storage.put_bytes(
            namespace="assessment_tasks",
            data=attachment.data,
            suffix=attachment.extension,
        )
        attachment_name = attachment.original_filename
        attachment_mime = attachment.mime_type

    now = utc_now()
    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        candidate_user_id=candidate.id,
        skill_id=skill.id,
        answers_json=answers,
        task_submission_text=cleaned_task,
        task_attachment_storage_key=storage_key,
        task_attachment_sha256=attachment_sha,
        task_attachment_name=attachment_name,
        task_attachment_mime=attachment_mime,
        mcq_score=mcq_score,
        status="submitted",
        submitted_at=now,
    )
    try:
        db.add(attempt)
        db.flush()

        mentor_id = _pick_mentor_user_id(db)
        if mentor_id is not None:
            db.add(
                MentorAssignment(
                    assessment_attempt_id=attempt.id,
                    mentor_user_id=mentor_id,
                    status="assigned",
                    assigned_at=now,
                )
            )
        record_audit_event(
            db,
            action="assessment.attempt_submitted",
            entity_type="assessment_attempt",
            entity_id=attempt.id,
            actor_user_id=candidate.id,
            metadata={
                "skill_slug": skill.slug,
                "mcq_score": float(mcq_score) if mcq_score is not None else None,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(attempt)
    except Exception:
        db.rollback()
        if storage_key and storage is not None:
            storage.delete(storage_key)
        raise

    return _to_attempt_response(attempt, skill)


def list_my_attempts(db: Session, user_id: uuid.UUID) -> list[AssessmentAttemptResponse]:
    rows = db.execute(
        select(AssessmentAttempt, Skill)
        .join(Skill, Skill.id == AssessmentAttempt.skill_id)
        .where(AssessmentAttempt.candidate_user_id == user_id)
        .order_by(desc(AssessmentAttempt.submitted_at))
    ).all()
    return [_to_attempt_response(a, s) for a, s in rows]


def download_attempt_attachment(
    db: Session,
    *,
    attempt_id: uuid.UUID,
    caller: User,
    caller_roles: list[str],
    storage: StorageBackend,
) -> tuple[bytes, str, str]:
    attempt = db.get(AssessmentAttempt, attempt_id)
    if attempt is None or not attempt.task_attachment_storage_key:
        raise AppError(status_code=404, code="NOT_FOUND", message="Attachment not found.")

    is_owner = attempt.candidate_user_id == caller.id
    is_admin = "admin" in caller_roles
    is_assigned_mentor = False
    if "mentor" in caller_roles:
        is_assigned_mentor = (
            db.scalar(
                select(MentorAssignment.id)
                .where(
                    MentorAssignment.assessment_attempt_id == attempt.id,
                    MentorAssignment.mentor_user_id == caller.id,
                )
                .limit(1)
            )
            is not None
        )
    if not (is_owner or is_admin or is_assigned_mentor):
        raise AppError(status_code=404, code="NOT_FOUND", message="Attachment not found.")

    try:
        data = storage.read_bytes(attempt.task_attachment_storage_key)
    except FileNotFoundError as exc:
        raise AppError(status_code=404, code="FILE_NOT_FOUND", message="File missing.") from exc
    return (
        data,
        attempt.task_attachment_mime or "application/octet-stream",
        attempt.task_attachment_name or "task-attachment",
    )
