"""ORM models for ScoringConfigVersion, Assessment, AssessmentAttempt, Evaluation, CandidateSkill."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.security import utc_now


class ScoringConfigVersion(Base):
    __tablename__ = "scoring_config_versions"
    __table_args__ = (
        CheckConstraint("version_number >= 1", name="ck_scoring_cfg_version_pos"),
        CheckConstraint(
            "practical_assessment_weight + project_quality_weight + project_defence_weight "
            "+ individual_contribution_weight + mentor_evaluation_weight = 100.00",
            name="ck_scoring_cfg_weights_sum_100",
        ),
        CheckConstraint(
            "practical_assessment_weight > 0 AND project_quality_weight > 0 AND "
            "project_defence_weight > 0 AND individual_contribution_weight > 0 AND "
            "mentor_evaluation_weight > 0",
            name="ck_scoring_cfg_weights_pos",
        ),
        CheckConstraint(
            "min_verified_coverage_pct > 0 AND min_verified_coverage_pct <= 100",
            name="ck_scoring_cfg_min_coverage",
        ),
        CheckConstraint(
            "min_teaching_score >= 0 AND min_teaching_score <= 100",
            name="ck_scoring_cfg_min_teaching",
        ),
        Index(
            "ix_scoring_cfg_one_active",
            "is_active",
            unique=True,
            postgresql_where=text("is_active = TRUE"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    practical_assessment_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    project_quality_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    project_defence_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    individual_contribution_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    mentor_evaluation_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    min_verified_coverage_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("55.00"), server_default="55.00"
    )
    min_teaching_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("70.00"), server_default="70.00"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )

    def weights_map(self) -> dict[str, Decimal]:
        return {
            "practical_assessment": self.practical_assessment_weight,
            "project_quality": self.project_quality_weight,
            "project_defence": self.project_defence_weight,
            "individual_contribution": self.individual_contribution_weight,
            "mentor_evaluation": self.mentor_evaluation_weight,
        }


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        UniqueConstraint("skill_id", "version_number", name="uq_assessments_skill_version"),
        CheckConstraint("version_number >= 1", name="ck_assessments_version_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    task_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        CheckConstraint(
            "mcq_score IS NULL OR (mcq_score >= 0 AND mcq_score <= 100)",
            name="ck_attempts_mcq_score_bounds",
        ),
        CheckConstraint(
            "mentor_task_score IS NULL OR (mentor_task_score >= 0 AND mentor_task_score <= 100)",
            name="ck_attempts_task_score_bounds",
        ),
        CheckConstraint(
            "status IN ('submitted', 'under_review', 'graded')",
            name="ck_attempts_status",
        ),
        Index("ix_attempts_candidate_skill", "candidate_user_id", "skill_id", text("submitted_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("assessments.id", ondelete="RESTRICT"), nullable=False
    )
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    answers_json: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    task_submission_text: Mapped[str] = mapped_column(Text, nullable=False)
    task_attachment_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    task_attachment_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    task_attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    task_attachment_mime: Mapped[str | None] = mapped_column(String(100), nullable=True)
    mcq_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    mentor_task_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="submitted", server_default="submitted"
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    graded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint(
            "candidate_user_id",
            "skill_id",
            "revision_number",
            name="uq_evaluations_candidate_skill_rev",
        ),
        CheckConstraint("revision_number >= 1", name="ck_evaluations_rev_pos"),
        CheckConstraint(
            "status IN ('draft', 'finalized', 'revision_requested', 'rejected')",
            name="ck_evaluations_status",
        ),
        CheckConstraint(
            "computed_score IS NULL OR (computed_score >= 0 AND computed_score <= 100)",
            name="ck_evaluations_score_bounds",
        ),
        CheckConstraint(
            "coverage_pct >= 0 AND coverage_pct <= 100",
            name="ck_evaluations_coverage_bounds",
        ),
        CheckConstraint(
            "verification_status IN ('unverified', 'verified')",
            name="ck_evaluations_verification_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    evidence_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidence_versions.id", ondelete="SET NULL"), nullable=True
    )
    assessment_attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assessment_attempts.id", ondelete="SET NULL"),
        nullable=True,
    )
    scoring_config_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("scoring_config_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    evaluator_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    supersedes_evaluation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="SET NULL"), nullable=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default="draft"
    )
    computed_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    coverage_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified", server_default="unverified"
    )
    defence_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    mentor_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_draft_used: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ai_draft_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("now()"),
    )

    components: Mapped[list["EvaluationComponent"]] = relationship(
        back_populates="evaluation", cascade="all, delete-orphan"
    )


class EvaluationComponent(Base):
    __tablename__ = "evaluation_components"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "component_key", name="uq_eval_component_key"),
        CheckConstraint(
            "component_key IN ('practical_assessment', 'project_quality', "
            "'project_defence', 'individual_contribution', 'mentor_evaluation')",
            name="ck_eval_components_key",
        ),
        CheckConstraint(
            "weight_pct > 0 AND weight_pct <= 100", name="ck_eval_components_weight_bounds"
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_eval_components_score_bounds",
        ),
        CheckConstraint(
            "component_status IN ('scored', 'unverified')",
            name="ck_eval_components_status",
        ),
        CheckConstraint(
            "(component_status = 'unverified' AND score IS NULL) OR "
            "(component_status = 'scored' AND score IS NOT NULL)",
            name="ck_eval_components_score_matches_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    evaluation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False
    )
    component_key: Mapped[str] = mapped_column(String(32), nullable=False)
    weight_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    component_status: Mapped[str] = mapped_column(String(16), nullable=False)
    carried_forward_from_component_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_components.id", ondelete="SET NULL"),
        nullable=True,
    )
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluation: Mapped[Evaluation] = relationship(back_populates="components")


class CandidateSkill(Base):
    """Current materialized snapshot per (user_id, skill_id)."""

    __tablename__ = "candidate_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_id", name="uq_candidate_skills_user_skill"),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_candidate_skills_score_bounds",
        ),
        CheckConstraint(
            "coverage_pct >= 0 AND coverage_pct <= 100",
            name="ck_candidate_skills_coverage_bounds",
        ),
        CheckConstraint(
            "verification_status IN ('unverified', 'verified')",
            name="ck_candidate_skills_verification_status",
        ),
        Index(
            "ix_candidate_skills_educator_lookup",
            "skill_id",
            "verification_status",
            text("score DESC"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    current_evaluation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="SET NULL"), nullable=True
    )
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    coverage_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    # Skill Verification status (separate from email ownership & identity review).
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified", server_default="unverified"
    )
    scoring_config_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("scoring_config_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("now()"),
    )
