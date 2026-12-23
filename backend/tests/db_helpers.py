"""Shared TRUNCATE SQL covering every SkillProof table (keeps roles seeded by migration)."""

TRUNCATE_ALL_SQL = (
    "TRUNCATE TABLE audit_logs, disputes, session_confirmations, ledger_transactions, "
    "learning_sessions, wallets, application_evidence_shares, applications, "
    "job_skill_requirements, jobs, credentials, candidate_skills, evaluation_components, "
    "evaluations, assessment_attempts, assessments, scoring_config_versions, "
    "mentor_assignments, evidence_versions, project_skills, projects, skills, "
    "identity_reviews, candidate_profiles, rate_limit_buckets, auth_tokens, "
    "user_sessions, user_roles, users RESTART IDENTITY CASCADE"
)
