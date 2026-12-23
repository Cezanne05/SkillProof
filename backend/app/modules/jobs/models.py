"""ORM models for Job, JobSkillRequirement, Application, ApplicationEvidenceShare."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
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


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'closed')", name="ck_jobs_status"),
        Index("ix_jobs_status_published", "status", text("published_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    recruiter_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    company_name: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    employment_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default="draft"
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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

    requirements: Mapped[list["JobSkillRequirement"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class JobSkillRequirement(Base):
    __tablename__ = "job_skill_requirements"
    __table_args__ = (
        UniqueConstraint("job_id", "skill_id", name="uq_job_skill_req"),
        CheckConstraint(
            "required_score > 0 AND required_score <= 100",
            name="ck_job_req_score_bounds",
        ),
        CheckConstraint("importance_weight > 0", name="ck_job_req_weight_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    required_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    importance_weight: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)

    job: Mapped[Job] = relationship(back_populates="requirements")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("job_id", "candidate_user_id", name="uq_application_job_candidate"),
        CheckConstraint(
            "status IN ('submitted', 'under_review', 'shortlisted', "
            "'interview', 'offered', 'rejected', 'withdrawn')",
            name="ck_applications_status",
        ),
        Index("ix_applications_job_status", "job_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="RESTRICT"), nullable=False
    )
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    cover_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    match_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="submitted", server_default="submitted"
    )
    recruiter_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("now()"),
    )

    shares: Mapped[list["ApplicationEvidenceShare"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationEvidenceShare(Base):
    __tablename__ = "application_evidence_shares"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(evidence_version_id, credential_id) = 1",
            name="ck_app_share_exactly_one",
        ),
        Index(
            "ix_app_share_unique_ev",
            "application_id",
            "evidence_version_id",
            unique=True,
            postgresql_where=text("evidence_version_id IS NOT NULL"),
        ),
        Index(
            "ix_app_share_unique_cred",
            "application_id",
            "credential_id",
            unique=True,
            postgresql_where=text("credential_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    evidence_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidence_versions.id", ondelete="RESTRICT"), nullable=True
    )
    credential_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("credentials.id", ondelete="RESTRICT"), nullable=True
    )
    shared_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )

    application: Mapped[Application] = relationship(back_populates="shares")
