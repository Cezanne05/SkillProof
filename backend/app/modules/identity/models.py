"""ORM model for IdentityReview (manual college email or institutional document review)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.security import utc_now


class IdentityReview(Base):
    __tablename__ = "identity_reviews"
    __table_args__ = (
        CheckConstraint(
            "evidence_type IN ('college_email', 'institutional_document')",
            name="ck_identity_reviews_evidence_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_identity_reviews_status",
        ),
        CheckConstraint(
            "document_size_bytes IS NULL OR "
            "(document_size_bytes > 0 AND document_size_bytes <= 10485760)",
            name="ck_identity_reviews_doc_size",
        ),
        CheckConstraint(
            "document_sha256 IS NULL OR document_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_identity_reviews_doc_sha256",
        ),
        CheckConstraint(
            "(evidence_type = 'college_email' AND college_email IS NOT NULL) OR "
            "(evidence_type = 'institutional_document' AND "
            "(document_storage_key IS NOT NULL OR document_deleted_at IS NOT NULL))",
            name="ck_identity_reviews_evidence_present",
        ),
        Index(
            "ix_identity_reviews_one_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_identity_reviews_status_created", "status", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    college_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    college_email_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    document_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    document_original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    document_mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    document_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    document_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Identity Review status (separate from email ownership and skill verification).
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default="pending"
    )
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    document_deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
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
