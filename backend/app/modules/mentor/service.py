"""Mentor review service: assignments, draft scoring, AI suggestions, and immutable finalization."""

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.core.security import utc_now
from app.modules.accounts.models import User
from app.modules.ai_assist.service import request_advisory_suggestions
from app.modules.assessments.models import (
    Assessment,
    AssessmentAttempt,
    CandidateSkill,
    Evaluation,
    EvaluationComponent,
    ScoringConfigVersion,
)
from app.modules.assessments.scoring import (
    COMPONENT_KEYS,
    ComponentInput,
    compute_evaluation_score,
    suggest_practical_score,
)
from app.modules.assessments.service import get_active_scoring_config, to_scoring_values
from app.modules.audit.service import record_audit_event
from app.modules.credentials.service import issue_credential_for_evaluation
from app.modules.identity.service import get_latest_identity_status
from app.modules.proofchain.models import (
    MentorAssignment,
    Project,
    ProjectSkill,
    Skill,
)


def _get_latest_finalized_components(
    db: Session, candidate_user_id: uuid.UUID, skill_id: uuid.UUID
) -> tuple[Evaluation | None, dict[str, EvaluationComponent]]:
    prev_eval = db.scalar(
        select(Evaluation)
        .options(joinedload(Evaluation.components))
        .where(
            Evaluation.candidate_user_id == candidate_user_id,
            Evaluation.skill_id == skill_id,
            Evaluation.status == "finalized",
        )
        .order_by(desc(Evaluation.revision_number))
        .limit(1)
    )
    if prev_eval is None:
        return None, {}
    return prev_eval, {c.component_key: c for c in prev_eval.components}


def _find_latest_attempt(
    db: Session, candidate_user_id: uuid.UUID, skill_id: uuid.UUID
) -> AssessmentAttempt | None:
    return db.scalar(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.candidate_user_id == candidate_user_id,
            AssessmentAttempt.skill_id == skill_id,
        )
        .order_by(desc(AssessmentAttempt.submitted_at))
        .limit(1)
    )


def _serialize_evaluation(ev: Evaluation, config_version: ScoringConfigVersion) -> dict[str, Any]:
    comp_map = {c.component_key: c for c in ev.components}
    return {
        "id": str(ev.id),
        "candidate_user_id": str(ev.candidate_user_id),
        "skill_id": str(ev.skill_id),
        "project_id": str(ev.project_id) if ev.project_id else None,
        "evidence_version_id": str(ev.evidence_version_id) if ev.evidence_version_id else None,
        "assessment_attempt_id": (
            str(ev.assessment_attempt_id) if ev.assessment_attempt_id else None
        ),
        "scoring_config_version_number": config_version.version_number,
        "revision_number": ev.revision_number,
        "supersedes_evaluation_id": (
            str(ev.supersedes_evaluation_id) if ev.supersedes_evaluation_id else None
        ),
        "status": ev.status,
        "computed_score": float(ev.computed_score) if ev.computed_score is not None else None,
        "coverage_pct": float(ev.coverage_pct),
        "verification_status": ev.verification_status,
        "defence_notes": ev.defence_notes,
        "mentor_feedback": ev.mentor_feedback,
        "ai_draft_used": ev.ai_draft_used,
        "finalized_at": ev.finalized_at.isoformat() if ev.finalized_at else None,
        "components": [
            {
                "component_key": key,
                "weight_pct": float(config_version.weights_map()[key]),
                "score": (
                    float(comp_map[key].score)
                    if (key in comp_map and comp_map[key].score is not None)
                    else None
                ),
                "component_status": (
                    comp_map[key].component_status if key in comp_map else "unverified"
                ),
                "carried_forward": bool(
                    key in comp_map and comp_map[key].carried_forward_from_component_id
                ),
                "rationale": comp_map[key].rationale if key in comp_map else None,
            }
            for key in COMPONENT_KEYS
        ],
    }


def list_mentor_queue(
    db: Session,
    *,
    mentor: User,
    status_filter: str | None = None,
) -> list[dict[str, Any]]:
    stmt = select(MentorAssignment).where(MentorAssignment.mentor_user_id == mentor.id)
    if status_filter and status_filter != "all":
        stmt = stmt.where(MentorAssignment.status == status_filter)
    assignments = db.scalars(stmt.order_by(desc(MentorAssignment.assigned_at))).all()

    items: list[dict[str, Any]] = []
    for a in assignments:
        if a.project_id is not None:
            proj = db.scalar(
                select(Project)
                .options(joinedload(Project.skill_links).joinedload(ProjectSkill.skill))
                .where(Project.id == a.project_id)
            )
            if proj is None:
                continue
            cand = db.get(User, proj.candidate_user_id)
            items.append(
                {
                    "assignment_id": str(a.id),
                    "kind": "project",
                    "status": a.status,
                    "assigned_at": a.assigned_at.isoformat(),
                    "completed_at": a.completed_at.isoformat() if a.completed_at else None,
                    "candidate_display_name": cand.display_name if cand else "Candidate",
                    "title": proj.title,
                    "project_id": str(proj.id),
                    "project_status": proj.status,
                    "skills": [
                        {"id": str(link.skill.id), "slug": link.skill.slug, "name": link.skill.name}
                        for link in proj.skill_links
                    ],
                }
            )
        elif a.assessment_attempt_id is not None:
            att = db.get(AssessmentAttempt, a.assessment_attempt_id)
            if att is None:
                continue
            cand = db.get(User, att.candidate_user_id)
            skill = db.get(Skill, att.skill_id)
            asm = db.get(Assessment, att.assessment_id)
            items.append(
                {
                    "assignment_id": str(a.id),
                    "kind": "assessment",
                    "status": a.status,
                    "assigned_at": a.assigned_at.isoformat(),
                    "completed_at": a.completed_at.isoformat() if a.completed_at else None,
                    "candidate_display_name": cand.display_name if cand else "Candidate",
                    "title": asm.title if asm else "Practical Assessment",
                    "assessment_attempt_id": str(att.id),
                    "attempt_status": att.status,
                    "mcq_score": float(att.mcq_score) if att.mcq_score is not None else None,
                    "skills": (
                        [{"id": str(skill.id), "slug": skill.slug, "name": skill.name}]
                        if skill
                        else []
                    ),
                }
            )
    return items


def _ensure_draft_evaluation(
    db: Session,
    *,
    mentor: User,
    candidate_user_id: uuid.UUID,
    skill_id: uuid.UUID,
    project_id: uuid.UUID | None,
    evidence_version_id: uuid.UUID | None,
    assessment_attempt_id: uuid.UUID | None,
    carry_forward_from_prior: bool,
) -> tuple[Evaluation, ScoringConfigVersion]:
    cfg = get_active_scoring_config(db)
    existing = db.scalar(
        select(Evaluation)
        .options(joinedload(Evaluation.components))
        .where(
            Evaluation.candidate_user_id == candidate_user_id,
            Evaluation.skill_id == skill_id,
            Evaluation.status == "draft",
        )
        .order_by(desc(Evaluation.revision_number))
        .limit(1)
    )
    if existing is not None:
        if project_id and existing.project_id is None:
            existing.project_id = project_id
        if evidence_version_id:
            existing.evidence_version_id = evidence_version_id
        if assessment_attempt_id:
            existing.assessment_attempt_id = assessment_attempt_id
        eval_cfg = db.get(ScoringConfigVersion, existing.scoring_config_version_id) or cfg
        return existing, eval_cfg

    prev_eval, prev_comps = _get_latest_finalized_components(db, candidate_user_id, skill_id)
    max_rev = int(
        db.scalar(
            select(func.coalesce(func.max(Evaluation.revision_number), 0)).where(
                Evaluation.candidate_user_id == candidate_user_id,
                Evaluation.skill_id == skill_id,
            )
        )
        or 0
    )

    latest_attempt = (
        db.get(AssessmentAttempt, assessment_attempt_id)
        if assessment_attempt_id
        else _find_latest_attempt(db, candidate_user_id, skill_id)
    )

    ev = Evaluation(
        candidate_user_id=candidate_user_id,
        skill_id=skill_id,
        project_id=project_id or (prev_eval.project_id if prev_eval else None),
        evidence_version_id=(
            evidence_version_id or (prev_eval.evidence_version_id if prev_eval else None)
        ),
        assessment_attempt_id=latest_attempt.id if latest_attempt else None,
        scoring_config_version_id=cfg.id,
        evaluator_user_id=mentor.id,
        supersedes_evaluation_id=prev_eval.id if prev_eval else None,
        revision_number=max_rev + 1,
        status="draft",
        computed_score=None,
        coverage_pct=Decimal("0.00"),
        verification_status="unverified",
    )
    db.add(ev)
    db.flush()

    # [OPEN-01] Reassessment carry-forward: carry forward prior scored project components
    # into the new immutable revision while keeping lineage links intact.
    weights = cfg.weights_map()
    scoring_inputs: list[ComponentInput] = []
    for key in COMPONENT_KEYS:
        carried_id: uuid.UUID | None = None
        score_val: Decimal | None = None
        rationale: str | None = None

        if (
            carry_forward_from_prior
            and key != "practical_assessment"
            and key in prev_comps
            and prev_comps[key].score is not None
        ):
            score_val = prev_comps[key].score
            carried_id = prev_comps[key].id
            rationale = f"Carried forward from evaluation rev {prev_eval.revision_number if prev_eval else '?'}"
        elif key == "practical_assessment" and latest_attempt is not None:
            suggested = suggest_practical_score(
                latest_attempt.mcq_score, latest_attempt.mentor_task_score
            )
            if latest_attempt.mentor_task_score is not None:
                score_val = suggested
                rationale = "Pre-populated from practical assessment (mentor may adjust)."

        comp = EvaluationComponent(
            evaluation_id=ev.id,
            component_key=key,
            weight_pct=weights[key],
            score=score_val,
            component_status="scored" if score_val is not None else "unverified",
            carried_forward_from_component_id=carried_id,
            rationale=rationale,
        )
        db.add(comp)
        scoring_inputs.append(ComponentInput(component_key=key, score=score_val))

    res = compute_evaluation_score(scoring_inputs, to_scoring_values(cfg))
    ev.computed_score = res.computed_score
    ev.coverage_pct = res.coverage_pct
    ev.verification_status = res.verification_status
    db.commit()

    hydrated = db.scalar(
        select(Evaluation)
        .options(joinedload(Evaluation.components))
        .where(Evaluation.id == ev.id)
    )
    assert hydrated is not None
    return hydrated, cfg


def _get_owned_assignment(
    db: Session, assignment_id: uuid.UUID, mentor: User
) -> MentorAssignment:
    assignment = db.get(MentorAssignment, assignment_id)
    if assignment is None or assignment.mentor_user_id != mentor.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Assignment not found.")
    return assignment


def get_mentor_assignment_detail(
    db: Session, *, assignment_id: uuid.UUID, mentor: User
) -> dict[str, Any]:
    assignment = _get_owned_assignment(db, assignment_id, mentor)
    cfg = get_active_scoring_config(db)

    project_payload: dict[str, Any] | None = None
    attempt_payload: dict[str, Any] | None = None
    target_skills: list[Skill] = []
    candidate_user_id: uuid.UUID
    project_id: uuid.UUID | None = None
    evidence_version_id: uuid.UUID | None = None
    attempt_id: uuid.UUID | None = None

    if assignment.project_id is not None:
        proj = db.scalar(
            select(Project)
            .options(
                joinedload(Project.skill_links).joinedload(ProjectSkill.skill),
                joinedload(Project.evidence_versions),
            )
            .where(Project.id == assignment.project_id)
        )
        if proj is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Project not found.")
        candidate_user_id = proj.candidate_user_id
        project_id = proj.id
        target_skills = sorted([link.skill for link in proj.skill_links], key=lambda s: s.name)
        versions = sorted(proj.evidence_versions, key=lambda v: v.version_number, reverse=True)
        evidence_version_id = versions[0].id if versions else None
        project_payload = {
            "id": str(proj.id),
            "title": proj.title,
            "description": proj.description,
            "individual_contribution": proj.individual_contribution,
            "repo_url": proj.repo_url,
            "demo_url": proj.demo_url,
            "status": proj.status,
            "evidence_versions": [
                {
                    "id": str(v.id),
                    "version_number": v.version_number,
                    "original_filename": v.original_filename,
                    "mime_type": v.mime_type,
                    "file_size_bytes": v.file_size_bytes,
                    "sha256_hash": v.sha256_hash,
                    "change_note": v.change_note,
                    "created_at": v.created_at.isoformat(),
                }
                for v in versions
            ],
        }
        # Also surface candidate's latest assessment attempt for the first skill if available.
        if target_skills:
            latest_att = _find_latest_attempt(db, candidate_user_id, target_skills[0].id)
            if latest_att is not None:
                attempt_id = latest_att.id
                asm = db.get(Assessment, latest_att.assessment_id)
                attempt_payload = {
                    "id": str(latest_att.id),
                    "title": asm.title if asm else "Practical Assessment",
                    "skill_id": str(latest_att.skill_id),
                    "mcq_score": (
                        float(latest_att.mcq_score) if latest_att.mcq_score is not None else None
                    ),
                    "mentor_task_score": (
                        float(latest_att.mentor_task_score)
                        if latest_att.mentor_task_score is not None
                        else None
                    ),
                    "task_prompt": asm.task_prompt if asm else "",
                    "task_submission_text": latest_att.task_submission_text,
                    "task_attachment_name": latest_att.task_attachment_name,
                    "status": latest_att.status,
                }
    else:
        assert assignment.assessment_attempt_id is not None
        att = db.get(AssessmentAttempt, assignment.assessment_attempt_id)
        if att is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Attempt not found.")
        candidate_user_id = att.candidate_user_id
        attempt_id = att.id
        skill = db.get(Skill, att.skill_id)
        asm = db.get(Assessment, att.assessment_id)
        if skill is not None:
            target_skills = [skill]
        attempt_payload = {
            "id": str(att.id),
            "title": asm.title if asm else "Practical Assessment",
            "skill_id": str(att.skill_id),
            "mcq_score": float(att.mcq_score) if att.mcq_score is not None else None,
            "mentor_task_score": (
                float(att.mentor_task_score) if att.mentor_task_score is not None else None
            ),
            "task_prompt": asm.task_prompt if asm else "",
            "task_submission_text": att.task_submission_text,
            "task_attachment_name": att.task_attachment_name,
            "status": att.status,
        }

    cand = db.get(User, candidate_user_id)
    evaluations_out: list[dict[str, Any]] = []
    for skill in target_skills:
        ev, eval_cfg = _ensure_draft_evaluation(
            db,
            mentor=mentor,
            candidate_user_id=candidate_user_id,
            skill_id=skill.id,
            project_id=project_id,
            evidence_version_id=evidence_version_id,
            assessment_attempt_id=attempt_id if (attempt_payload and attempt_payload["skill_id"] == str(skill.id)) else None,
            carry_forward_from_prior=True,
        )
        serialized = _serialize_evaluation(ev, eval_cfg)
        serialized["skill_slug"] = skill.slug
        serialized["skill_name"] = skill.name
        evaluations_out.append(serialized)

    return {
        "assignment_id": str(assignment.id),
        "kind": "project" if project_payload else "assessment",
        "status": assignment.status,
        "candidate_display_name": cand.display_name if cand else "Candidate",
        "candidate_identity_status": get_latest_identity_status(db, candidate_user_id),
        "scoring_config": {
            "version_number": cfg.version_number,
            "min_verified_coverage_pct": float(cfg.min_verified_coverage_pct),
            "min_teaching_score": float(cfg.min_teaching_score),
            "weights": {k: float(v) for k, v in cfg.weights_map().items()},
        },
        "project": project_payload,
        "assessment_attempt": attempt_payload,
        "evaluations": evaluations_out,
    }


def _apply_components_and_compute(
    db: Session,
    *,
    evaluation: Evaluation,
    config_version: ScoringConfigVersion,
    components_payload: list[dict[str, Any]],
) -> None:
    existing_map = {c.component_key: c for c in evaluation.components}
    weights = config_version.weights_map()
    submitted_map: dict[str, dict[str, Any]] = {
        str(item["component_key"]): item for item in components_payload
    }
    scoring_inputs: list[ComponentInput] = []

    for key in COMPONENT_KEYS:
        item = submitted_map.get(key)
        raw_score = item.get("score") if item else None
        rationale = (str(item.get("rationale") or "").strip()[:1000] or None) if item else None
        score_dec: Decimal | None = None
        if raw_score is not None:
            score_dec = Decimal(str(raw_score)).quantize(Decimal("0.01"))
            if score_dec < 0 or score_dec > 100:
                raise AppError(
                    status_code=422,
                    code="SCORE_OUT_OF_RANGE",
                    message=f"Score for {key} must be between 0 and 100.",
                )

        if key in existing_map:
            comp = existing_map[key]
            # Clear carry-forward link if mentor explicitly overwrote score.
            if comp.score != score_dec:
                comp.carried_forward_from_component_id = None
            comp.score = score_dec
            comp.component_status = "scored" if score_dec is not None else "unverified"
            if item is not None:
                comp.rationale = rationale
        else:
            comp = EvaluationComponent(
                evaluation_id=evaluation.id,
                component_key=key,
                weight_pct=weights[key],
                score=score_dec,
                component_status="scored" if score_dec is not None else "unverified",
                rationale=rationale,
            )
            db.add(comp)

        scoring_inputs.append(ComponentInput(component_key=key, score=score_dec))

    result = compute_evaluation_score(scoring_inputs, to_scoring_values(config_version))
    evaluation.computed_score = result.computed_score
    evaluation.coverage_pct = result.coverage_pct
    evaluation.verification_status = result.verification_status


def _load_evaluation_for_mentor(
    db: Session, evaluation_id: uuid.UUID, mentor: User
) -> tuple[Evaluation, ScoringConfigVersion]:
    ev = db.scalar(
        select(Evaluation)
        .options(joinedload(Evaluation.components))
        .where(Evaluation.id == evaluation_id)
    )
    if ev is None or ev.evaluator_user_id != mentor.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Evaluation not found.")
    if ev.status == "finalized":
        raise AppError(
            status_code=409,
            code="EVALUATION_IMMUTABLE",
            message="Finalized evaluations are immutable.",
        )
    cfg = db.get(ScoringConfigVersion, ev.scoring_config_version_id)
    assert cfg is not None
    return ev, cfg


def save_evaluation_draft(
    db: Session,
    *,
    evaluation_id: uuid.UUID,
    mentor: User,
    components: list[dict[str, Any]],
    defence_notes: str | None,
    mentor_feedback: str | None,
    mentor_task_score: float | None,
    ai_draft_used: bool,
) -> dict[str, Any]:
    ev, cfg = _load_evaluation_for_mentor(db, evaluation_id, mentor)
    if mentor_task_score is not None and ev.assessment_attempt_id is not None:
        att = db.get(AssessmentAttempt, ev.assessment_attempt_id)
        if att is not None:
            att.mentor_task_score = Decimal(str(mentor_task_score)).quantize(Decimal("0.01"))
    _apply_components_and_compute(
        db, evaluation=ev, config_version=cfg, components_payload=components
    )
    ev.defence_notes = defence_notes
    ev.mentor_feedback = mentor_feedback
    ev.ai_draft_used = ev.ai_draft_used or ai_draft_used
    db.commit()
    db.refresh(ev)
    return _serialize_evaluation(ev, cfg)


def finalize_evaluation(
    db: Session,
    *,
    evaluation_id: uuid.UUID,
    mentor: User,
    decision: str,  # 'approve' | 'request_revision' | 'reject'
    components: list[dict[str, Any]],
    defence_notes: str | None,
    mentor_feedback: str | None,
    mentor_task_score: float | None = None,
    ai_draft_used: bool = False,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    ev, cfg = _load_evaluation_for_mentor(db, evaluation_id, mentor)
    now = utc_now()

    if mentor_task_score is not None and ev.assessment_attempt_id is not None:
        att = db.get(AssessmentAttempt, ev.assessment_attempt_id)
        if att is not None:
            att.mentor_task_score = Decimal(str(mentor_task_score)).quantize(Decimal("0.01"))
            att.graded_by = mentor.id
            att.graded_at = now
            att.status = "graded"

    _apply_components_and_compute(
        db, evaluation=ev, config_version=cfg, components_payload=components
    )
    ev.defence_notes = defence_notes
    ev.mentor_feedback = mentor_feedback
    ev.ai_draft_used = ev.ai_draft_used or ai_draft_used
    ev.finalized_at = now
    # Flush component updates while evaluation status is still 'draft' so the
    # PostgreSQL immutability trigger accepts them before finalizing the parent row.
    db.flush()

    issued_credential_token: str | None = None
    if decision == "approve":
        ev.status = "finalized"
        if ev.assessment_attempt_id is not None:
            att = db.get(AssessmentAttempt, ev.assessment_attempt_id)
            if att is not None:
                att.status = "graded"
                att.graded_by = mentor.id
                att.graded_at = now

        # Update materialized candidate_skills snapshot (only finalized approvals update Passport).
        cs = db.scalar(
            select(CandidateSkill).where(
                CandidateSkill.user_id == ev.candidate_user_id,
                CandidateSkill.skill_id == ev.skill_id,
            )
        )
        if cs is None:
            cs = CandidateSkill(
                user_id=ev.candidate_user_id,
                skill_id=ev.skill_id,
            )
            db.add(cs)
        cs.current_evaluation_id = ev.id
        cs.score = ev.computed_score
        cs.coverage_pct = ev.coverage_pct
        cs.verification_status = ev.verification_status
        cs.scoring_config_version_id = cfg.id
        cs.updated_at = now

        if ev.project_id is not None:
            proj = db.get(Project, ev.project_id)
            if proj is not None:
                proj.status = "approved"
                proj.decided_at = now

        # [OPEN-02] & [OPEN-04] Issue signed credential only when skill is verified
        # AND identity review is approved.
        candidate = db.get(User, ev.candidate_user_id)
        skill = db.get(Skill, ev.skill_id)
        id_status = get_latest_identity_status(db, ev.candidate_user_id)
        if (
            ev.verification_status == "verified"
            and id_status == "approved"
            and candidate is not None
            and skill is not None
        ):
            cred = issue_credential_for_evaluation(
                db,
                evaluation=ev,
                candidate=candidate,
                skill=skill,
                config_version=cfg,
                actor_user_id=mentor.id,
                issued_at=now,
                request_id=request_id,
                ip_address=ip_address,
            )
            issued_credential_token = cred.public_token

        # Mark related mentor assignments completed.
        if ev.project_id is not None:
            for a in db.scalars(
                select(MentorAssignment).where(
                    MentorAssignment.project_id == ev.project_id,
                    MentorAssignment.mentor_user_id == mentor.id,
                )
            ).all():
                a.status = "completed"
                a.completed_at = now
        if ev.assessment_attempt_id is not None:
            for a in db.scalars(
                select(MentorAssignment).where(
                    MentorAssignment.assessment_attempt_id == ev.assessment_attempt_id,
                    MentorAssignment.mentor_user_id == mentor.id,
                )
            ).all():
                a.status = "completed"
                a.completed_at = now

    elif decision == "request_revision":
        ev.status = "revision_requested"
        if ev.project_id is not None:
            proj = db.get(Project, ev.project_id)
            if proj is not None:
                proj.status = "revision_requested"
                proj.decided_at = now
    elif decision == "reject":
        ev.status = "rejected"
        if ev.project_id is not None:
            proj = db.get(Project, ev.project_id)
            if proj is not None:
                proj.status = "rejected"
                proj.decided_at = now
            for a in db.scalars(
                select(MentorAssignment).where(
                    MentorAssignment.project_id == ev.project_id,
                    MentorAssignment.mentor_user_id == mentor.id,
                )
            ).all():
                a.status = "completed"
                a.completed_at = now
    else:
        raise AppError(status_code=422, code="INVALID_DECISION", message="Invalid decision.")

    record_audit_event(
        db,
        action=f"evaluation.{decision}",
        entity_type="evaluation",
        entity_id=ev.id,
        actor_user_id=mentor.id,
        actor_role_snapshot="mentor",
        metadata={
            "candidate_user_id": str(ev.candidate_user_id),
            "computed_score": float(ev.computed_score) if ev.computed_score is not None else None,
            "coverage_pct": float(ev.coverage_pct),
            "verification_status": ev.verification_status,
            "credential_issued": issued_credential_token is not None,
        },
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(ev)
    out = _serialize_evaluation(ev, cfg)
    out["issued_credential_token"] = issued_credential_token
    return out


def suggest_for_assignment(
    db: Session, *, assignment_id: uuid.UUID, mentor: User, mode: str
) -> dict[str, Any]:
    assignment = _get_owned_assignment(db, assignment_id, mentor)
    skill_name = "Software Engineering"
    project_summary: str | None = None
    contribution_summary: str | None = None
    task_summary: str | None = None

    if assignment.project_id is not None:
        proj = db.scalar(
            select(Project)
            .options(joinedload(Project.skill_links).joinedload(ProjectSkill.skill))
            .where(Project.id == assignment.project_id)
        )
        if proj is not None:
            project_summary = proj.description
            contribution_summary = proj.individual_contribution
            if proj.skill_links:
                skill_name = ", ".join(link.skill.name for link in proj.skill_links)
    elif assignment.assessment_attempt_id is not None:
        att = db.get(AssessmentAttempt, assignment.assessment_attempt_id)
        if att is not None:
            task_summary = att.task_submission_text
            skill = db.get(Skill, att.skill_id)
            if skill is not None:
                skill_name = skill.name

    res = request_advisory_suggestions(
        mode=mode,
        skill_name=skill_name,
        project_summary=project_summary,
        contribution_summary=contribution_summary,
        task_summary=task_summary,
    )
    return {
        "available": res.available,
        "mode": res.mode,
        "advisory_only": res.advisory_only,
        "ai_generated": res.ai_generated,
        "model": res.model,
        "message": res.message,
        "suggestions": res.suggestions,
    }


def admin_list_mentors(db: Session) -> list[dict[str, Any]]:
    from app.modules.accounts.models import Role, UserRole

    mentors = db.scalars(
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "mentor", User.is_active.is_(True))
    ).all()
    items: list[dict[str, Any]] = []
    for m in mentors:
        active_count = int(
            db.scalar(
                select(func.count(MentorAssignment.id)).where(
                    MentorAssignment.mentor_user_id == m.id,
                    MentorAssignment.status.in_(("assigned", "in_review")),
                )
            )
            or 0
        )
        items.append(
            {
                "user_id": str(m.id),
                "display_name": m.display_name,
                "email": m.email,
                "active_assignments": active_count,
            }
        )
    return items
