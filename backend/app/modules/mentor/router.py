"""Mentor review API endpoints & admin mentor roster."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.modules.accounts.dependencies import AuthContext, require_csrf, require_roles
from app.modules.accounts.service import extract_client_ip
from app.modules.mentor.service import (
    admin_list_mentors,
    finalize_evaluation,
    get_mentor_assignment_detail,
    list_mentor_queue,
    save_evaluation_draft,
    suggest_for_assignment,
)

router = APIRouter()


class AiSuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["defence_questions", "feedback_draft"] = "defence_questions"


class ComponentScoreInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    component_key: Literal[
        "practical_assessment",
        "project_quality",
        "project_defence",
        "individual_contribution",
        "mentor_evaluation",
    ]
    score: float | None = Field(default=None, ge=0, le=100)
    rationale: str | None = Field(default=None, max_length=1000)


class DraftEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    components: list[ComponentScoreInput]
    defence_notes: str | None = Field(default=None, max_length=4000)
    mentor_feedback: str | None = Field(default=None, max_length=4000)
    mentor_task_score: float | None = Field(default=None, ge=0, le=100)
    ai_draft_used: bool = False


class FinalizeEvaluationRequest(DraftEvaluationRequest):
    decision: Literal["approve", "request_revision", "reject"]


@router.get("/mentor/queue", tags=["mentor"])
def get_queue(
    status: str | None = Query(default=None, pattern="^(all|assigned|in_review|completed)$"),
    mentor: AuthContext = Depends(require_roles("mentor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return list_mentor_queue(db, mentor=mentor.user, status_filter=status)


@router.get("/mentor/assignments/{assignment_id}", tags=["mentor"])
def get_assignment(
    assignment_id: uuid.UUID,
    mentor: AuthContext = Depends(require_roles("mentor")),
    db: Session = Depends(get_db),
) -> dict:
    return get_mentor_assignment_detail(db, assignment_id=assignment_id, mentor=mentor.user)


@router.post("/mentor/assignments/{assignment_id}/ai-suggest", tags=["mentor"])
def post_ai_suggest(
    assignment_id: uuid.UUID,
    payload: AiSuggestRequest,
    auth: AuthContext = Depends(require_csrf),
    _mentor: AuthContext = Depends(require_roles("mentor")),
    db: Session = Depends(get_db),
) -> dict:
    return suggest_for_assignment(
        db, assignment_id=assignment_id, mentor=auth.user, mode=payload.mode
    )


@router.put("/mentor/evaluations/{evaluation_id}/draft", tags=["mentor"])
def put_draft_evaluation(
    evaluation_id: uuid.UUID,
    payload: DraftEvaluationRequest,
    auth: AuthContext = Depends(require_csrf),
    _mentor: AuthContext = Depends(require_roles("mentor")),
    db: Session = Depends(get_db),
) -> dict:
    return save_evaluation_draft(
        db,
        evaluation_id=evaluation_id,
        mentor=auth.user,
        components=[c.model_dump() for c in payload.components],
        defence_notes=payload.defence_notes,
        mentor_feedback=payload.mentor_feedback,
        mentor_task_score=payload.mentor_task_score,
        ai_draft_used=payload.ai_draft_used,
    )


@router.post("/mentor/evaluations/{evaluation_id}/finalize", tags=["mentor"])
def post_finalize_evaluation(
    evaluation_id: uuid.UUID,
    payload: FinalizeEvaluationRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _mentor: AuthContext = Depends(require_roles("mentor")),
    db: Session = Depends(get_db),
) -> dict:
    return finalize_evaluation(
        db,
        evaluation_id=evaluation_id,
        mentor=auth.user,
        decision=payload.decision,
        components=[c.model_dump() for c in payload.components],
        defence_notes=payload.defence_notes,
        mentor_feedback=payload.mentor_feedback,
        mentor_task_score=payload.mentor_task_score,
        ai_draft_used=payload.ai_draft_used,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )


@router.get("/admin/mentors", tags=["admin"])
def get_admin_mentors(
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return admin_list_mentors(db)
