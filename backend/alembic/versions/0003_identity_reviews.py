"""Identity review table with one-pending partial unique index and integrity checks.

Revision ID: 0003_identity_reviews
Revises: 0002_accounts_wallet_audit
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_identity_reviews"
down_revision: str | None = "0002_accounts_wallet_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "identity_reviews",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_type", sa.String(length=32), nullable=False),
        sa.Column("college_email", sa.String(length=255), nullable=True),
        sa.Column("college_email_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("document_storage_key", sa.String(length=255), nullable=True),
        sa.Column("document_original_name", sa.String(length=255), nullable=True),
        sa.Column("document_mime_type", sa.String(length=100), nullable=True),
        sa.Column("document_size_bytes", sa.Integer(), nullable=True),
        sa.Column("document_sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("document_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "evidence_type IN ('college_email', 'institutional_document')",
            name="ck_identity_reviews_evidence_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_identity_reviews_status",
        ),
        sa.CheckConstraint(
            "document_size_bytes IS NULL OR "
            "(document_size_bytes > 0 AND document_size_bytes <= 10485760)",
            name="ck_identity_reviews_doc_size",
        ),
        sa.CheckConstraint(
            "document_sha256 IS NULL OR document_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_identity_reviews_doc_sha256",
        ),
        sa.CheckConstraint(
            "(evidence_type = 'college_email' AND college_email IS NOT NULL) OR "
            "(evidence_type = 'institutional_document' AND "
            "(document_storage_key IS NOT NULL OR document_deleted_at IS NOT NULL))",
            name="ck_identity_reviews_evidence_present",
        ),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_identity_reviews_one_pending",
        "identity_reviews",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_identity_reviews_status_created",
        "identity_reviews",
        ["status", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_table("identity_reviews")
