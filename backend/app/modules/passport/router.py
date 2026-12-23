"""Digital Skill Passport API aggregating 3 statuses, skills, eval history, credentials, sessions."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_db
from app.modules.accounts.dependencies import AuthContext, get_current_auth
from app.modules.accounts.service import build_user_summary
from app.modules.assessments.models import CandidateSkill, Evaluation, ScoringConfigVersion
from app.modules.assessments.scoring import COMPONENT_KEYS
from app.modules.credentials.service import list_my_credentials
from app.modules.proofchain.models import Skill

router = APIRouter()


@router.get("/passport", tags=["passport"])
def get_my_passport(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user_summary = build_user_summary(db, auth.user)
    skills = db.scalars(select(Skill).where(Skill.is_active.is_(True)).order_by(asc(Skill.name))).all()
    cs_map = {
        cs.skill_id: cs
        for cs in db.scalars(
            select(CandidateSkill).where(CandidateSkill.user_id == auth.user.id)
        ).all()
    }
    cfg_map = {
        cfg.id: cfg
        for cfg in db.scalars(select(ScoringConfigVersion)).all()
    }

    skill_entries: list[dict[str, Any]] = []
    for skill in skills:
        cs = cs_map.get(skill.id)
        components_out: list[dict[str, Any]] = []
        config_ver_num: int | None = None
        if cs is not None and cs.current_evaluation_id is not None:
            ev = db.scalar(
                select(Evaluation)
                .options(joinedload(Evaluation.components))
                .where(Evaluation.id == cs.current_evaluation_id)
            )
            if ev is not None:
                cfg = cfg_map.get(ev.scoring_config_version_id)
                config_ver_num = cfg.version_number if cfg else None
                comp_by_key = {c.component_key: c for c in ev.components}
                for key in COMPONENT_KEYS:
                    c = comp_by_key.get(key)
                    components_out.append(
                        {
                            "component_key": key,
                            "weight_pct": (
                                float(c.weight_pct)
                                if c is not None
                                else (float(cfg.weights_map()[key]) if cfg else 0.0)
                            ),
                            "score": float(c.score) if (c and c.score is not None) else None,
                            "component_status": c.component_status if c else "unverified",
                            "carried_forward": bool(c and c.carried_forward_from_component_id),
                        }
                    )
        skill_entries.append(
            {
                "skill_id": str(skill.id),
                "skill_slug": skill.slug,
                "skill_name": skill.name,
                "category": skill.category,
                "score": float(cs.score) if (cs and cs.score is not None) else None,
                "coverage_pct": float(cs.coverage_pct) if cs else 0.0,
                "verification_status": cs.verification_status if cs else "unverified",
                "teaching_eligible": bool(
                    cs
                    and cs.verification_status == "verified"
                    and cs.score is not None
                    and cs.score >= 70
                ),
                "scoring_config_version": config_ver_num,
                "components": components_out,
                "updated_at": cs.updated_at.isoformat() if cs else None,
            }
        )

    history_rows = (
        db.execute(
            select(Evaluation, Skill)
            .join(Skill, Skill.id == Evaluation.skill_id)
            .where(
                Evaluation.candidate_user_id == auth.user.id,
                Evaluation.status.in_(("finalized", "revision_requested", "rejected")),
            )
            .order_by(desc(Evaluation.finalized_at), desc(Evaluation.revision_number))
        ).all()
    )
    evaluation_history = [
        {
            "id": str(ev.id),
            "skill_slug": s.slug,
            "skill_name": s.name,
            "revision_number": ev.revision_number,
            "status": ev.status,
            "computed_score": float(ev.computed_score) if ev.computed_score is not None else None,
            "coverage_pct": float(ev.coverage_pct),
            "verification_status": ev.verification_status,
            "mentor_feedback": ev.mentor_feedback,
            "scoring_config_version": (
                cfg_map[ev.scoring_config_version_id].version_number
                if ev.scoring_config_version_id in cfg_map
                else None
            ),
            "finalized_at": ev.finalized_at.isoformat() if ev.finalized_at else None,
        }
        for ev, s in history_rows
    ]

    credentials = list_my_credentials(db, auth.user.id)

    from app.modules.skillbarter.models import LearningSession

    learning_activity: list[dict[str, Any]] = []
    sess_rows = db.execute(
        select(LearningSession, Skill)
        .join(Skill, Skill.id == LearningSession.skill_id)
        .where(
            (LearningSession.learner_user_id == auth.user.id)
            | (LearningSession.educator_user_id == auth.user.id)
        )
        .order_by(desc(LearningSession.created_at))
        .limit(20)
    ).all()
    for sess, s in sess_rows:
        learning_activity.append(
            {
                "session_id": str(sess.id),
                "role": "learner" if sess.learner_user_id == auth.user.id else "educator",
                "skill_name": s.name,
                "mode": sess.mode,
                "duration_minutes": sess.duration_minutes,
                "status": sess.status,
                "affects_score": False,
                "created_at": sess.created_at.isoformat(),
            }
        )

    return {
        "display_name": user_summary.display_name,
        "statuses": user_summary.statuses.model_dump(),
        "skills": skill_entries,
        "evaluation_history": evaluation_history,
        "credentials": credentials,
        "learning_activity": learning_activity,
    }
