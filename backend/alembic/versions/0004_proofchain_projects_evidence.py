"""ProofChain tables: skills, projects, project_skills, evidence_versions, mentor_assignments.

Revision ID: 0004_proofchain_projects
Revises: 0003_identity_reviews
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_proofchain_projects"
down_revision: str | None = "0003_identity_reviews"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skills",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("slug"),
    )

    op.create_table(
        "projects",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("candidate_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("individual_contribution", sa.Text(), nullable=False),
        sa.Column("repo_url", sa.String(length=255), nullable=True),
        sa.Column("demo_url", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column("latest_version_number", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("latest_version_number >= 0", name="ck_projects_latest_version_non_neg"),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted', 'under_review', "
            "'revision_requested', 'approved', 'rejected')",
            name="ck_projects_status",
        ),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_projects_candidate_created",
        "projects",
        ["candidate_user_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "project_skills",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("project_id", "skill_id"),
    )

    op.create_table(
        "evidence_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("change_note", sa.String(length=500), nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "file_size_bytes > 0 AND file_size_bytes <= 20971520",
            name="ck_evidence_file_size_bounds",
        ),
        sa.CheckConstraint("sha256_hash ~ '^[0-9a-f]{64}$'", name="ck_evidence_sha256_hex"),
        sa.CheckConstraint("version_number >= 1", name="ck_evidence_version_positive"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "version_number", name="uq_evidence_project_version"),
        sa.UniqueConstraint("storage_key"),
    )
    op.execute(
        """
        CREATE TRIGGER trg_evidence_versions_immutable
        BEFORE UPDATE OR DELETE ON evidence_versions
        FOR EACH ROW EXECUTE FUNCTION forbid_mutation();
        """
    )

    op.create_table(
        "mentor_assignments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        # FK to assessment_attempts added in Slice 5 migration.
        sa.Column("assessment_attempt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mentor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="assigned", nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "num_nonnulls(project_id, assessment_attempt_id) >= 1",
            name="ck_mentor_assignments_target_present",
        ),
        sa.CheckConstraint(
            "status IN ('assigned', 'in_review', 'completed', 'reassigned')",
            name="ck_mentor_assignments_status",
        ),
        sa.ForeignKeyConstraint(["assigned_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mentor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_mentor_assignments_mentor_status", "mentor_assignments", ["mentor_user_id", "status"]
    )


def downgrade() -> None:
    op.drop_table("mentor_assignments")
    op.execute("DROP TRIGGER IF EXISTS trg_evidence_versions_immutable ON evidence_versions;")
    op.drop_table("evidence_versions")
    op.drop_table("project_skills")
    op.drop_table("projects")
    op.drop_table("skills")
