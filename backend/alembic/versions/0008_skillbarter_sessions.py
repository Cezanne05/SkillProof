"""SkillBarter tables: learning_sessions, session_confirmations, disputes, ledger FK.

Revision ID: 0008_skillbarter_sessions
Revises: 0007_jobs_applications
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_skillbarter_sessions"
down_revision: str | None = "0007_jobs_applications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "learning_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("mode", sa.String(length=24), nullable=False),
        sa.Column("learner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("educator_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exchange_skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="requested", nullable=False),
        sa.Column("topic_notes", sa.Text(), nullable=True),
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
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "duration_minutes >= 15 AND duration_minutes <= 240",
            name="ck_sessions_duration_bounds",
        ),
        sa.CheckConstraint("learner_user_id <> educator_user_id", name="ck_sessions_distinct_users"),
        sa.CheckConstraint(
            "(mode = 'direct_exchange' AND exchange_skill_id IS NOT NULL) OR "
            "(mode = 'credits' AND exchange_skill_id IS NULL)",
            name="ck_sessions_exchange_skill_mode",
        ),
        sa.CheckConstraint("mode IN ('credits', 'direct_exchange')", name="ck_sessions_mode"),
        sa.CheckConstraint(
            "status IN ('requested', 'accepted', 'awaiting_confirmation', "
            "'completed', 'declined', 'cancelled', 'disputed', 'resolved')",
            name="ck_sessions_status",
        ),
        sa.ForeignKeyConstraint(["educator_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exchange_skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["learner_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sessions_educator_status", "learning_sessions", ["educator_user_id", "status"])
    op.create_index("ix_sessions_learner_status", "learning_sessions", ["learner_user_id", "status"])

    op.create_foreign_key(
        "fk_ledger_session_id",
        "ledger_transactions",
        "learning_sessions",
        ["session_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_table(
        "session_confirmations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(["session_id"], ["learning_sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "user_id", name="uq_session_confirmations_user"),
    )

    op.create_table(
        "disputes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opened_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="open", nullable=False),
        sa.Column("resolution_type", sa.String(length=24), nullable=True),
        sa.Column("learner_refund_minutes", sa.Integer(), nullable=True),
        sa.Column("educator_payout_minutes", sa.Integer(), nullable=True),
        sa.Column("resolved_by_admin_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "educator_payout_minutes IS NULL OR educator_payout_minutes >= 0",
            name="ck_disputes_payout_non_neg",
        ),
        sa.CheckConstraint(
            "learner_refund_minutes IS NULL OR learner_refund_minutes >= 0",
            name="ck_disputes_refund_non_neg",
        ),
        sa.CheckConstraint(
            "resolution_type IS NULL OR resolution_type IN "
            "('refund_learner', 'pay_educator', 'split', 'direct_exchange_closed')",
            name="ck_disputes_resolution_type",
        ),
        sa.CheckConstraint("status IN ('open', 'under_review', 'resolved')", name="ck_disputes_status"),
        sa.ForeignKeyConstraint(["opened_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["learning_sessions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id"),
    )


def downgrade() -> None:
    op.drop_table("disputes")
    op.drop_table("session_confirmations")
    op.drop_constraint("fk_ledger_session_id", "ledger_transactions", type_="foreignkey")
    op.drop_table("learning_sessions")
