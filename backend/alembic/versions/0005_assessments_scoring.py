"""Assessments, scoring config versions, evaluations, components, and candidate_skills.

Revision ID: 0005_assessments_scoring
Revises: 0004_proofchain_projects
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_assessments_scoring"
down_revision: str | None = "0004_proofchain_projects"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scoring_config_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("practical_assessment_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("project_quality_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("project_defence_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("individual_contribution_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("mentor_evaluation_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column(
            "min_verified_coverage_pct",
            sa.Numeric(5, 2),
            server_default="55.00",
            nullable=False,
        ),
        sa.Column(
            "min_teaching_score",
            sa.Numeric(5, 2),
            server_default="70.00",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "practical_assessment_weight + project_quality_weight + project_defence_weight "
            "+ individual_contribution_weight + mentor_evaluation_weight = 100.00",
            name="ck_scoring_cfg_weights_sum_100",
        ),
        sa.CheckConstraint(
            "practical_assessment_weight > 0 AND project_quality_weight > 0 AND "
            "project_defence_weight > 0 AND individual_contribution_weight > 0 AND "
            "mentor_evaluation_weight > 0",
            name="ck_scoring_cfg_weights_pos",
        ),
        sa.CheckConstraint(
            "min_verified_coverage_pct > 0 AND min_verified_coverage_pct <= 100",
            name="ck_scoring_cfg_min_coverage",
        ),
        sa.CheckConstraint(
            "min_teaching_score >= 0 AND min_teaching_score <= 100",
            name="ck_scoring_cfg_min_teaching",
        ),
        sa.CheckConstraint("version_number >= 1", name="ck_scoring_cfg_version_pos"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_number"),
    )
    op.create_index(
        "ix_scoring_cfg_one_active",
        "scoring_config_versions",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active = TRUE"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_scoring_cfg_weight_edit()
        RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'scoring_config_versions rows cannot be deleted';
            END IF;
            IF NEW.practical_assessment_weight <> OLD.practical_assessment_weight
               OR NEW.project_quality_weight <> OLD.project_quality_weight
               OR NEW.project_defence_weight <> OLD.project_defence_weight
               OR NEW.individual_contribution_weight <> OLD.individual_contribution_weight
               OR NEW.mentor_evaluation_weight <> OLD.mentor_evaluation_weight
               OR NEW.min_verified_coverage_pct <> OLD.min_verified_coverage_pct
               OR NEW.min_teaching_score <> OLD.min_teaching_score THEN
                RAISE EXCEPTION 'scoring_config_versions weights are immutable; create a new version';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_scoring_cfg_immutable
        BEFORE UPDATE OR DELETE ON scoring_config_versions
        FOR EACH ROW EXECUTE FUNCTION forbid_scoring_cfg_weight_edit();
        """
    )

    op.create_table(
        "assessments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("questions_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("task_prompt", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version_number >= 1", name="ck_assessments_version_pos"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("skill_id", "version_number", name="uq_assessments_skill_version"),
    )

    op.create_table(
        "assessment_attempts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("answers_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("task_submission_text", sa.Text(), nullable=False),
        sa.Column("task_attachment_storage_key", sa.String(length=255), nullable=True),
        sa.Column("task_attachment_sha256", sa.String(length=64), nullable=True),
        sa.Column("task_attachment_name", sa.String(length=255), nullable=True),
        sa.Column("task_attachment_mime", sa.String(length=100), nullable=True),
        sa.Column("mcq_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("mentor_task_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="submitted", nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("graded_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "mcq_score IS NULL OR (mcq_score >= 0 AND mcq_score <= 100)",
            name="ck_attempts_mcq_score_bounds",
        ),
        sa.CheckConstraint(
            "mentor_task_score IS NULL OR (mentor_task_score >= 0 AND mentor_task_score <= 100)",
            name="ck_attempts_task_score_bounds",
        ),
        sa.CheckConstraint(
            "status IN ('submitted', 'under_review', 'graded')", name="ck_attempts_status"
        ),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["graded_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_attempts_candidate_skill",
        "assessment_attempts",
        ["candidate_user_id", "skill_id", sa.text("submitted_at DESC")],
    )

    op.create_foreign_key(
        "fk_mentor_assignments_attempt",
        "mentor_assignments",
        "assessment_attempts",
        ["assessment_attempt_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_table(
        "evaluations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("candidate_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assessment_attempt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("scoring_config_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evaluator_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supersedes_evaluation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("computed_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("coverage_pct", sa.Numeric(5, 2), server_default="0.00", nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=24),
            server_default="unverified",
            nullable=False,
        ),
        sa.Column("defence_notes", sa.Text(), nullable=True),
        sa.Column("mentor_feedback", sa.Text(), nullable=True),
        sa.Column("ai_draft_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ai_draft_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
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
            "computed_score IS NULL OR (computed_score >= 0 AND computed_score <= 100)",
            name="ck_evaluations_score_bounds",
        ),
        sa.CheckConstraint(
            "coverage_pct >= 0 AND coverage_pct <= 100", name="ck_evaluations_coverage_bounds"
        ),
        sa.CheckConstraint("revision_number >= 1", name="ck_evaluations_rev_pos"),
        sa.CheckConstraint(
            "status IN ('draft', 'finalized', 'revision_requested', 'rejected')",
            name="ck_evaluations_status",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'verified')",
            name="ck_evaluations_verification_status",
        ),
        sa.ForeignKeyConstraint(
            ["assessment_attempt_id"], ["assessment_attempts.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["evaluator_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["evidence_version_id"], ["evidence_versions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["scoring_config_version_id"], ["scoring_config_versions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["supersedes_evaluation_id"], ["evaluations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "candidate_user_id",
            "skill_id",
            "revision_number",
            name="uq_evaluations_candidate_skill_rev",
        ),
    )

    op.create_table(
        "evaluation_components",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("component_key", sa.String(length=32), nullable=False),
        sa.Column("weight_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("component_status", sa.String(length=16), nullable=False),
        sa.Column("carried_forward_from_component_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "component_key IN ('practical_assessment', 'project_quality', "
            "'project_defence', 'individual_contribution', 'mentor_evaluation')",
            name="ck_eval_components_key",
        ),
        sa.CheckConstraint(
            "component_status IN ('scored', 'unverified')", name="ck_eval_components_status"
        ),
        sa.CheckConstraint(
            "(component_status = 'unverified' AND score IS NULL) OR "
            "(component_status = 'scored' AND score IS NOT NULL)",
            name="ck_eval_components_score_matches_status",
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_eval_components_score_bounds",
        ),
        sa.CheckConstraint(
            "weight_pct > 0 AND weight_pct <= 100", name="ck_eval_components_weight_bounds"
        ),
        sa.ForeignKeyConstraint(
            ["carried_forward_from_component_id"],
            ["evaluation_components.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["evaluation_id"], ["evaluations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("evaluation_id", "component_key", name="uq_eval_component_key"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_finalized_evaluation_edit()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.status = 'finalized' THEN
                RAISE EXCEPTION 'Finalized evaluation % is immutable', OLD.id;
            END IF;
            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_evaluations_finalized_immutable
        BEFORE UPDATE OR DELETE ON evaluations
        FOR EACH ROW EXECUTE FUNCTION forbid_finalized_evaluation_edit();

        CREATE OR REPLACE FUNCTION forbid_finalized_component_edit()
        RETURNS TRIGGER AS $$
        DECLARE
            parent_status TEXT;
            target_eval_id UUID;
        BEGIN
            target_eval_id := COALESCE(NEW.evaluation_id, OLD.evaluation_id);
            SELECT status INTO parent_status FROM evaluations WHERE id = target_eval_id;
            IF parent_status = 'finalized' THEN
                RAISE EXCEPTION 'Components of finalized evaluation % are immutable', target_eval_id;
            END IF;
            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_eval_components_finalized_immutable
        BEFORE INSERT OR UPDATE OR DELETE ON evaluation_components
        FOR EACH ROW EXECUTE FUNCTION forbid_finalized_component_edit();
        """
    )

    op.create_table(
        "candidate_skills",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("current_evaluation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("coverage_pct", sa.Numeric(5, 2), server_default="0.00", nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=24),
            server_default="unverified",
            nullable=False,
        ),
        sa.Column("scoring_config_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "coverage_pct >= 0 AND coverage_pct <= 100", name="ck_candidate_skills_coverage_bounds"
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_candidate_skills_score_bounds",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'verified')",
            name="ck_candidate_skills_verification_status",
        ),
        sa.ForeignKeyConstraint(
            ["current_evaluation_id"], ["evaluations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["scoring_config_version_id"], ["scoring_config_versions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "skill_id", name="uq_candidate_skills_user_skill"),
    )
    op.create_index(
        "ix_candidate_skills_educator_lookup",
        "candidate_skills",
        ["skill_id", "verification_status", sa.text("score DESC")],
    )


def downgrade() -> None:
    op.drop_table("candidate_skills")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_eval_components_finalized_immutable ON evaluation_components;"
    )
    op.execute("DROP FUNCTION IF EXISTS forbid_finalized_component_edit();")
    op.execute("DROP TRIGGER IF EXISTS trg_evaluations_finalized_immutable ON evaluations;")
    op.execute("DROP FUNCTION IF EXISTS forbid_finalized_evaluation_edit();")
    op.drop_table("evaluation_components")
    op.drop_table("evaluations")
    op.drop_constraint("fk_mentor_assignments_attempt", "mentor_assignments", type_="foreignkey")
    op.drop_table("assessment_attempts")
    op.drop_table("assessments")
    op.execute("DROP TRIGGER IF EXISTS trg_scoring_cfg_immutable ON scoring_config_versions;")
    op.execute("DROP FUNCTION IF EXISTS forbid_scoring_cfg_weight_edit();")
    op.drop_table("scoring_config_versions")
