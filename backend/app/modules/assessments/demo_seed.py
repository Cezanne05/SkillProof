"""Idempotent seed data for Phase 2: Maya's React/SQL snapshots, Arjun's SQL 82 + credentials."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.modules.accounts.models import User
from app.modules.assessments.models import (
    CandidateSkill,
    Evaluation,
    EvaluationComponent,
    ScoringConfigVersion,
)
from app.modules.assessments.scoring import (
    COMPONENT_KEYS,
    ComponentInput,
    compute_evaluation_score,
)
from app.modules.assessments.service import get_active_scoring_config, to_scoring_values
from app.modules.credentials.service import issue_credential_for_evaluation
from app.modules.proofchain.models import Skill


def _seed_finalized_skill(
    db: Session,
    *,
    candidate: User,
    mentor: User,
    skill: Skill,
    cfg: ScoringConfigVersion,
    scores: dict[str, Decimal | None],
    feedback: str,
) -> Evaluation:
    existing = db.scalar(
        select(Evaluation).where(
            Evaluation.candidate_user_id == candidate.id,
            Evaluation.skill_id == skill.id,
            Evaluation.revision_number == 1,
        )
    )
    if existing is not None:
        return existing

    now = utc_now()
    weights = cfg.weights_map()
    res = compute_evaluation_score(
        [ComponentInput(k, scores.get(k)) for k in COMPONENT_KEYS],
        to_scoring_values(cfg),
    )
    ev = Evaluation(
        candidate_user_id=candidate.id,
        skill_id=skill.id,
        scoring_config_version_id=cfg.id,
        evaluator_user_id=mentor.id,
        revision_number=1,
        status="draft",
        computed_score=res.computed_score,
        coverage_pct=res.coverage_pct,
        verification_status=res.verification_status,
        defence_notes="Synthetic demo oral defence record.",
        mentor_feedback=feedback,
        finalized_at=now,
    )
    db.add(ev)
    db.flush()

    for key in COMPONENT_KEYS:
        sc = scores.get(key)
        db.add(
            EvaluationComponent(
                evaluation_id=ev.id,
                component_key=key,
                weight_pct=weights[key],
                score=sc,
                component_status="scored" if sc is not None else "unverified",
                rationale="Synthetic demo rubric entry." if sc is not None else None,
            )
        )
    db.flush()
    ev.status = "finalized"

    cs = db.scalar(
        select(CandidateSkill).where(
            CandidateSkill.user_id == candidate.id,
            CandidateSkill.skill_id == skill.id,
        )
    )
    if cs is None:
        cs = CandidateSkill(user_id=candidate.id, skill_id=skill.id)
        db.add(cs)
    cs.current_evaluation_id = ev.id
    cs.score = res.computed_score
    cs.coverage_pct = res.coverage_pct
    cs.verification_status = res.verification_status
    cs.scoring_config_version_id = cfg.id
    cs.updated_at = now
    db.flush()
    return ev


def seed_phase2_snapshots(db: Session) -> None:
    cfg = get_active_scoring_config(db)
    maya = db.scalar(select(User).where(User.email == "maya.patel@skillproof.example"))
    arjun = db.scalar(select(User).where(User.email == "arjun.nair@skillproof.example"))
    mentor = db.scalar(select(User).where(User.email == "mentor@skillproof.example"))
    admin = db.scalar(select(User).where(User.email == "admin@skillproof.example"))
    react = db.scalar(select(Skill).where(Skill.slug == "react"))
    sql = db.scalar(select(Skill).where(Skill.slug == "sql"))
    docker = db.scalar(select(Skill).where(Skill.slug == "docker"))
    if not (maya and arjun and mentor and admin and react and sql and docker):
        return

    # Maya: React = 85 verified (85% coverage — practical+project+defence+mentor),
    #       SQL = 45 verified (70% coverage — practical+project+contribution),
    #       REST APIs = unverified (no evaluation). Matches brief example!
    maya_react_ev = _seed_finalized_skill(
        db,
        candidate=maya,
        mentor=mentor,
        skill=react,
        cfg=cfg,
        scores={
            "practical_assessment": Decimal("85"),
            "project_quality": Decimal("85"),
            "project_defence": Decimal("85"),
            "individual_contribution": None,
            "mentor_evaluation": Decimal("85"),
        },
        feedback="Strong component composition, accessible forms, and clear state management.",
    )
    _seed_finalized_skill(
        db,
        candidate=maya,
        mentor=mentor,
        skill=sql,
        cfg=cfg,
        scores={
            "practical_assessment": Decimal("45"),
            "project_quality": Decimal("45"),
            "project_defence": None,
            "individual_contribution": Decimal("45"),
            "mentor_evaluation": None,
        },
        feedback="Solid basics, needs practice with joins, indexing, and transactional locking.",
    )
    if maya_react_ev.verification_status == "verified":
        issue_credential_for_evaluation(
            db,
            evaluation=maya_react_ev,
            candidate=maya,
            skill=react,
            config_version=cfg,
            actor_user_id=mentor.id,
        )

    # Arjun: SQL = 82 verified (100% coverage) -> eligible Peer Educator for SQL!
    arjun_sql_ev = _seed_finalized_skill(
        db,
        candidate=arjun,
        mentor=mentor,
        skill=sql,
        cfg=cfg,
        scores={
            "practical_assessment": Decimal("82"),
            "project_quality": Decimal("82"),
            "project_defence": Decimal("82"),
            "individual_contribution": Decimal("82"),
            "mentor_evaluation": Decimal("82"),
        },
        feedback="Consistent relational design, constraints, and locking strategy.",
    )
    issue_credential_for_evaluation(
        db,
        evaluation=arjun_sql_ev,
        candidate=arjun,
        skill=sql,
        config_version=cfg,
        actor_user_id=mentor.id,
    )

    # Demo revoked credential on Arjun's Docker skill for public verification testing.
    arjun_docker_ev = _seed_finalized_skill(
        db,
        candidate=arjun,
        mentor=mentor,
        skill=docker,
        cfg=cfg,
        scores={
            "practical_assessment": Decimal("74"),
            "project_quality": Decimal("74"),
            "project_defence": None,
            "individual_contribution": None,
            "mentor_evaluation": None,
        },
        feedback="Synthetic demo evaluation later revoked for testing.",
    )
    revoked_cred = issue_credential_for_evaluation(
        db,
        evaluation=arjun_docker_ev,
        candidate=arjun,
        skill=docker,
        config_version=cfg,
        actor_user_id=mentor.id,
    )
    if revoked_cred.status == "active":
        revoked_cred.status = "revoked"
        revoked_cred.revoked_at = utc_now()
        revoked_cred.revoked_by = admin.id
        revoked_cred.revocation_reason_code = "DEMO_REVOCATION"
        revoked_cred.revocation_notes = "Seeded revoked credential for public check demo."

    db.commit()
