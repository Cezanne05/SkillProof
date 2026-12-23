"""Pydantic v2 schemas for scoring config and practical assessments."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ScoringConfigResponse(BaseModel):
    id: uuid.UUID
    version_number: int
    practical_assessment_weight: float
    project_quality_weight: float
    project_defence_weight: float
    individual_contribution_weight: float
    mentor_evaluation_weight: float
    min_verified_coverage_pct: float
    min_teaching_score: float
    is_active: bool
    created_at: datetime


class ScoringConfigCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    practical_assessment_weight: Decimal = Field(gt=0, le=100)
    project_quality_weight: Decimal = Field(gt=0, le=100)
    project_defence_weight: Decimal = Field(gt=0, le=100)
    individual_contribution_weight: Decimal = Field(gt=0, le=100)
    mentor_evaluation_weight: Decimal = Field(gt=0, le=100)
    min_verified_coverage_pct: Decimal = Field(default=Decimal("55.00"), gt=0, le=100)
    min_teaching_score: Decimal = Field(default=Decimal("70.00"), ge=0, le=100)

    @model_validator(mode="after")
    def sum_must_equal_100(self) -> "ScoringConfigCreateRequest":
        total = (
            self.practical_assessment_weight
            + self.project_quality_weight
            + self.project_defence_weight
            + self.individual_contribution_weight
            + self.mentor_evaluation_weight
        )
        if total != Decimal("100"):
            raise ValueError(f"Component weights must sum to exactly 100.00 (got {total}).")
        return self


class AssessmentOptionPublic(BaseModel):
    id: str
    text: str


class AssessmentQuestionPublic(BaseModel):
    id: str
    prompt: str
    options: list[AssessmentOptionPublic]


class AssessmentSummaryResponse(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_slug: str
    skill_name: str
    skill_category: str
    version_number: int
    title: str
    question_count: int
    current_score: float | None
    current_coverage_pct: float
    current_verification_status: Literal["unverified", "verified"]


class AssessmentDetailResponse(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_slug: str
    skill_name: str
    version_number: int
    title: str
    instructions: str
    questions: list[AssessmentQuestionPublic]
    task_prompt: str
    no_code_execution_notice: str = (
        "Pilot assessments do not execute code on the server. "
        "Submit your written solution or safe artifact for mentor grading."
    )


class AssessmentAttemptResponse(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    skill_id: uuid.UUID
    skill_slug: str
    skill_name: str
    status: Literal["submitted", "under_review", "graded"]
    mcq_score: float | None
    mentor_task_score: float | None
    task_submission_text: str
    task_attachment_name: str | None
    submitted_at: datetime
    graded_at: datetime | None
