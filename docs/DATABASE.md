# SkillProof — Database Schema & Integrity Design

**Status:** Approved (2026-12-23)  
**Database:** PostgreSQL 16  
**ORM / Migrations:** SQLAlchemy 2.x (typed) + Alembic

---

## 1. Global Conventions

- **Primary keys:** `UUID` (generated application-side `uuid4` or PostgreSQL `gen_random_uuid()`) except `roles` (`smallint`/code) and `scoring_config_versions` (integer version + UUID).
- **Timestamps:** `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`).
- **Time credits:** `INTEGER` **minutes** (never floats, never decimal hours).
- **Scores & weights:** `NUMERIC(5,2)` (0.00–100.00) or `INTEGER` where specified; calculations use `Decimal` on backend.
- **No merged verification flag:** `users.email_verified_at`, `identity_reviews.status`, and `candidate_skills.verification_status` live in three distinct tables/columns.
- **Database-enforced integrity:** Foreign keys with explicit `ON DELETE` rules, `UNIQUE` constraints, partial unique indexes, `CHECK` constraints, and append-only triggers on immutable tables.

---

## 2. Entity Relationship Overview

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : grants
    users ||--o| candidate_profiles : owns
    users ||--o{ identity_reviews : submits
    users ||--o{ user_sessions : holds
    users ||--o{ auth_tokens : receives
    users ||--o| wallets : owns
    wallets ||--o{ ledger_transactions : records

    users ||--o{ projects : creates
    projects ||--o{ evidence_versions : stores
    projects ||--o{ mentor_assignments : assigned_to
    users ||--o{ mentor_assignments : reviews

    skills ||--o{ candidate_skills : tracks
    users ||--o{ candidate_skills : earns
    skills ||--o{ assessments : defines
    assessments ||--o{ assessment_attempts : has
    users ||--o{ assessment_attempts : takes

    scoring_config_versions ||--o{ evaluations : configures
    users ||--o{ evaluations : evaluated_for
    skills ||--o{ evaluations : evaluates
    projects ||--o{ evaluations : evidences
    assessment_attempts ||--o{ evaluations : supplies
    evaluations ||--o{ evaluation_components : contains
    evaluations ||--o{ credentials : issues
    users ||--o{ credentials : holds
    skills ||--o{ credentials : certifies

    users ||--o{ jobs : posts
    jobs ||--o{ job_skill_requirements : requires
    skills ||--o{ job_skill_requirements : required_by
    jobs ||--o{ applications : receives
    users ||--o{ applications : submits
    applications ||--o{ application_evidence_shares : shares
    evidence_versions ||--o{ application_evidence_shares : shared_in

    users ||--o{ learning_sessions : learner_or_educator
    skills ||--o{ learning_sessions : teaches
    learning_sessions ||--o{ session_confirmations : confirmed_by
    learning_sessions ||--o{ disputes : escalated_to
    users ||--o{ audit_logs : performs
```

---

## 3. Core Tables (Minimum 21 Required Entities + Operational Support)

All 21 entities from the brief are marked `[REQ]`; supporting operational tables are marked `[SUP]`.

### 3.1 Accounts, Roles & Auth

#### `users` `[REQ: User]`
| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `email` | `CITEXT` or `VARCHAR(255)` | NOT NULL, UNIQUE (stored lowercase) |
| `password_hash` | `TEXT` | NOT NULL (Argon2id) |
| `full_name` | `VARCHAR(120)` | NOT NULL (private; not on public credential check) |
| `display_name` | `VARCHAR(80)` | NOT NULL (public-safe alias) |
| `email_verified_at` | `TIMESTAMPTZ` | NULL — **Account Ownership status** |
| `age_confirmed_18_plus` | `BOOLEAN` | NOT NULL, CHECK (`age_confirmed_18_plus = TRUE`) |
| `age_confirmed_at` | `TIMESTAMPTZ` | NOT NULL |
| `recruiter_approval_status` | `VARCHAR(30)` | NOT NULL DEFAULT `'not_applicable'`, CHECK IN (`'not_applicable'`, `'pending'`, `'approved'`, `'rejected'`, `'suspended'`) |
| `recruiter_approved_by` | `UUID` | NULL, FK -> `users(id)` |
| `recruiter_approved_at` | `TIMESTAMPTZ` | NULL |
| `is_active` | `BOOLEAN` | NOT NULL DEFAULT TRUE |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NOT NULL |

#### `roles` `[REQ: Role]`
| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `SMALLSERIAL` | PK |
| `code` | `VARCHAR(32)` | NOT NULL, UNIQUE, CHECK IN (`'candidate'`, `'peer_educator'`, `'recruiter'`, `'mentor'`, `'admin'`) |
| `label` | `VARCHAR(64)` | NOT NULL |

#### `user_roles` `[SUP]`
- `user_id UUID FK -> users(id) ON DELETE CASCADE`
- `role_id SMALLINT FK -> roles(id) ON DELETE RESTRICT`
- `granted_by UUID NULL FK -> users(id)`
- `granted_at TIMESTAMPTZ NOT NULL`
- PK `(user_id, role_id)`

#### `user_sessions` `[SUP]`
- `id UUID PK`, `user_id UUID FK -> users(id) ON DELETE CASCADE`, `session_token_hash CHAR(64) UNIQUE NOT NULL`, `csrf_token_hash CHAR(64) NOT NULL`, `created_at`, `expires_at`, `revoked_at NULL`, `user_agent VARCHAR(255) NULL`, `ip_address INET NULL`.
- Index on `(user_id, revoked_at, expires_at)`.

#### `auth_tokens` `[SUP]`
- Single-use hashed tokens for email verification, college email confirmation, and password reset.
- `id UUID PK`, `user_id UUID FK -> users(id) ON DELETE CASCADE`, `purpose VARCHAR(32) CHECK IN ('email_verify','password_reset','college_email_verify')`, `token_hash CHAR(64) UNIQUE NOT NULL`, `target_email VARCHAR(255) NULL`, `expires_at TIMESTAMPTZ NOT NULL`, `consumed_at TIMESTAMPTZ NULL`, `created_at`.

#### `rate_limit_buckets` `[SUP]`
- `bucket_key VARCHAR(160) PK`, `window_start TIMESTAMPTZ NOT NULL`, `hit_count INTEGER NOT NULL CHECK (hit_count >= 0)`, `updated_at TIMESTAMPTZ NOT NULL`.

---

### 3.2 Candidate Profile & Identity Review (ProofChain)

#### `candidate_profiles` `[REQ: CandidateProfile]`
| Column | Type | Constraints |
| --- | --- | --- |
| `user_id` | `UUID` | PK, FK -> `users(id) ON DELETE CASCADE` |
| `headline` | `VARCHAR(160)` | NULL |
| `bio` | `TEXT` | NULL |
| `location` | `VARCHAR(120)` | NULL |
| `portfolio_url` | `VARCHAR(255)` | NULL |
| `is_accepting_learners` | `BOOLEAN` | NOT NULL DEFAULT TRUE |
| `preferred_teaching_mode` | `VARCHAR(24)` | NOT NULL DEFAULT `'both'`, CHECK IN (`'credits'`, `'direct_exchange'`, `'both'`) |
| `show_score_on_public_credential` | `BOOLEAN` | NOT NULL DEFAULT TRUE |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

#### `identity_reviews` `[REQ: IdentityReview]`
| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `user_id` | `UUID` | NOT NULL, FK -> `users(id) ON DELETE RESTRICT` |
| `evidence_type` | `VARCHAR(32)` | NOT NULL, CHECK IN (`'college_email'`, `'institutional_document'`) |
| `college_email` | `VARCHAR(255)` | NULL (required if `college_email` type) |
| `college_email_confirmed_at` | `TIMESTAMPTZ` | NULL |
| `document_storage_key` | `VARCHAR(255)` | NULL (private UUID key; cleared after 90-day purge) |
| `document_original_name` | `VARCHAR(255)` | NULL (sanitized basename only) |
| `document_mime_type` | `VARCHAR(100)` | NULL |
| `document_size_bytes` | `INTEGER` | NULL, CHECK (`document_size_bytes IS NULL OR (document_size_bytes > 0 AND document_size_bytes <= 10485760)`) |
| `document_sha256` | `CHAR(64)` | NULL |
| `status` | `VARCHAR(24)` | NOT NULL DEFAULT `'pending'`, CHECK IN (`'pending'`, `'approved'`, `'rejected'`) — **Identity Review status** |
| `reviewer_user_id` | `UUID` | NULL, FK -> `users(id)` |
| `decision_notes` | `TEXT` | NULL (private) |
| `decided_at` | `TIMESTAMPTZ` | NULL |
| `document_deleted_at` | `TIMESTAMPTZ` | NULL |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NOT NULL |

- Partial UNIQUE index: at most one active `'pending'` review per `user_id` (`WHERE status = 'pending'`).
- CHECK constraint: `(evidence_type = 'college_email' AND college_email IS NOT NULL) OR (evidence_type = 'institutional_document' AND (document_storage_key IS NOT NULL OR document_deleted_at IS NOT NULL))`.

---

### 3.3 Skills, Config & Passport

#### `skills` `[REQ: Skill]`
- `id UUID PK`, `slug VARCHAR(64) UNIQUE NOT NULL`, `name VARCHAR(100) UNIQUE NOT NULL`, `category VARCHAR(64) NOT NULL`, `description TEXT NOT NULL`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_at`.

#### `scoring_config_versions` `[SUP]`
- Immutable versioned configuration for provisional weights and thresholds.
- `id UUID PK`, `version_number INTEGER UNIQUE NOT NULL CHECK (version_number >= 1)`
- `practical_assessment_weight NUMERIC(5,2) NOT NULL` (default `30.00`)
- `project_quality_weight NUMERIC(5,2) NOT NULL` (default `25.00`)
- `project_defence_weight NUMERIC(5,2) NOT NULL` (default `20.00`)
- `individual_contribution_weight NUMERIC(5,2) NOT NULL` (default `15.00`)
- `mentor_evaluation_weight NUMERIC(5,2) NOT NULL` (default `10.00`)
- `min_verified_coverage_pct NUMERIC(5,2) NOT NULL DEFAULT 55.00 CHECK (min_verified_coverage_pct > 0 AND min_verified_coverage_pct <= 100)`
- `min_teaching_score NUMERIC(5,2) NOT NULL DEFAULT 70.00 CHECK (min_teaching_score BETWEEN 0 AND 100)`
- `is_active BOOLEAN NOT NULL DEFAULT FALSE`, `created_by UUID NULL FK -> users(id)`, `created_at`.
- CHECK: sum of the 5 component weights `= 100.00`.
- Partial UNIQUE index: only one row with `is_active = TRUE`.
- Trigger prevents `UPDATE` on weight columns after creation (only `is_active` toggle allowed when superseded).

#### `candidate_skills` `[REQ: CandidateSkill]`
Current materialized snapshot per `(user_id, skill_id)` updated atomically when an `Evaluation` is finalized.
- `id UUID PK`
- `user_id UUID NOT NULL FK -> users(id) ON DELETE CASCADE`
- `skill_id UUID NOT NULL FK -> skills(id) ON DELETE RESTRICT`
- `current_evaluation_id UUID NULL FK -> evaluations(id)`
- `score NUMERIC(5,2) NULL CHECK (score IS NULL OR (score BETWEEN 0 AND 100))`
- `coverage_pct NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (coverage_pct BETWEEN 0 AND 100)`
- `verification_status VARCHAR(24) NOT NULL DEFAULT 'unverified' CHECK (verification_status IN ('unverified', 'verified'))` — **Skill Verification status**
- `scoring_config_version_id UUID NULL FK -> scoring_config_versions(id)`
- `updated_at TIMESTAMPTZ NOT NULL`
- UNIQUE `(user_id, skill_id)`.
- CHECK: `verification_status = 'unverified' OR (score IS NOT NULL AND coverage_pct >= 55.00)`. *(Active config threshold also checked in service; 55% floor or dynamic check enforced.)*

---

### 3.4 Projects, Evidence & Mentor Assignments (ProofChain)

#### `projects` `[REQ: Project]`
- `id UUID PK`, `candidate_user_id UUID NOT NULL FK -> users(id) ON DELETE RESTRICT`
- `title VARCHAR(160) NOT NULL`, `description TEXT NOT NULL`, `individual_contribution TEXT NOT NULL`
- `repo_url VARCHAR(255) NULL`, `demo_url VARCHAR(255) NULL`
- `status VARCHAR(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','submitted','under_review','revision_requested','approved','rejected'))`
- `latest_version_number INTEGER NOT NULL DEFAULT 0 CHECK (latest_version_number >= 0)`
- `submitted_at TIMESTAMPTZ NULL`, `decided_at TIMESTAMPTZ NULL`, `created_at`, `updated_at`.

#### `project_skills` `[SUP]`
- Join table mapping a project to 1..N target skills (`[OPEN-03]`):
- `project_id UUID FK -> projects(id) ON DELETE CASCADE`, `skill_id UUID FK -> skills(id) ON DELETE RESTRICT`, PK `(project_id, skill_id)`.

#### `evidence_versions` `[REQ: EvidenceVersion]`
**Immutable (append-only)** table enforced by PostgreSQL `BEFORE UPDATE OR DELETE` trigger raising an exception.
- `id UUID PK`, `project_id UUID NOT NULL FK -> projects(id) ON DELETE RESTRICT`
- `version_number INTEGER NOT NULL CHECK (version_number >= 1)`
- `storage_key VARCHAR(255) NOT NULL UNIQUE`
- `original_filename VARCHAR(255) NOT NULL`
- `mime_type VARCHAR(100) NOT NULL`
- `file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 20971520)` *(20 MB)*
- `sha256_hash CHAR(64) NOT NULL` *(lowercase hex regex check `~ '^[0-9a-f]{64}$'`)*
- `change_note VARCHAR(500) NULL`
- `uploaded_by UUID NOT NULL FK -> users(id)`
- `created_at TIMESTAMPTZ NOT NULL`
- UNIQUE `(project_id, version_number)`.

#### `mentor_assignments` `[SUP]`
- `id UUID PK`, `project_id UUID NULL FK -> projects(id)`, `assessment_attempt_id UUID NULL FK -> assessment_attempts(id)`, `mentor_user_id UUID NOT NULL FK -> users(id)`, `assigned_by UUID NULL FK -> users(id)`, `status VARCHAR(24) NOT NULL DEFAULT 'assigned' CHECK (status IN ('assigned','in_review','completed','reassigned'))`, `assigned_at`, `completed_at NULL`.
- CHECK: `num_nonnulls(project_id, assessment_attempt_id) >= 1`.

---

### 3.5 Assessments, Evaluations & Credentials (SkillProof Core)

#### `assessments` `[REQ: Assessment]`
Versioned practical assessment definition per skill (no code execution).
- `id UUID PK`, `skill_id UUID NOT NULL FK -> skills(id) ON DELETE RESTRICT`
- `version_number INTEGER NOT NULL CHECK (version_number >= 1)`
- `title VARCHAR(160) NOT NULL`, `instructions TEXT NOT NULL`
- `questions_json JSONB NOT NULL` *(structured MCQs + answer keys never sent to candidate)*
- `task_prompt TEXT NOT NULL` *(written/artifact task graded by mentor)*
- `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_at`.
- UNIQUE `(skill_id, version_number)`.

#### `assessment_attempts` `[SUP]`
- `id UUID PK`, `assessment_id UUID NOT NULL FK -> assessments(id)`, `candidate_user_id UUID NOT NULL FK -> users(id)`, `skill_id UUID NOT NULL FK -> skills(id)`
- `answers_json JSONB NOT NULL`, `task_submission_text TEXT NOT NULL`, `task_attachment_storage_key VARCHAR(255) NULL`, `task_attachment_sha256 CHAR(64) NULL`, `task_attachment_name VARCHAR(255) NULL`
- `mcq_score NUMERIC(5,2) NULL CHECK (mcq_score IS NULL OR mcq_score BETWEEN 0 AND 100)`
- `mentor_task_score NUMERIC(5,2) NULL CHECK (mentor_task_score IS NULL OR mentor_task_score BETWEEN 0 AND 100)`
- `status VARCHAR(24) NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted','under_review','graded'))`
- `submitted_at`, `graded_by UUID NULL FK -> users(id)`, `graded_at NULL`.

#### `evaluations` `[REQ: Evaluation]`
Immutable once `status = 'finalized'`. Trigger blocks edits/deletes on finalized rows.
- `id UUID PK`
- `candidate_user_id UUID NOT NULL FK -> users(id)`
- `skill_id UUID NOT NULL FK -> skills(id)`
- `project_id UUID NULL FK -> projects(id)`
- `evidence_version_id UUID NULL FK -> evidence_versions(id)`
- `assessment_attempt_id UUID NULL FK -> assessment_attempts(id)`
- `scoring_config_version_id UUID NOT NULL FK -> scoring_config_versions(id)`
- `evaluator_user_id UUID NOT NULL FK -> users(id)` *(mentor)*
- `supersedes_evaluation_id UUID NULL FK -> evaluations(id)` *(for reassessments)*
- `revision_number INTEGER NOT NULL CHECK (revision_number >= 1)`
- `status VARCHAR(24) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','finalized','revision_requested','rejected'))`
- `computed_score NUMERIC(5,2) NULL CHECK (computed_score IS NULL OR computed_score BETWEEN 0 AND 100)`
- `coverage_pct NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (coverage_pct BETWEEN 0 AND 100)`
- `verification_status VARCHAR(24) NOT NULL DEFAULT 'unverified' CHECK (verification_status IN ('unverified','verified'))`
- `defence_notes TEXT NULL`, `mentor_feedback TEXT NULL`
- `ai_draft_used BOOLEAN NOT NULL DEFAULT FALSE`, `ai_draft_json JSONB NULL` *(advisory record only)*
- `finalized_at TIMESTAMPTZ NULL`, `created_at`, `updated_at`.
- UNIQUE `(candidate_user_id, skill_id, revision_number)`.

#### `evaluation_components` `[REQ: EvaluationComponent]`
- `id UUID PK`, `evaluation_id UUID NOT NULL FK -> evaluations(id) ON DELETE CASCADE`
- `component_key VARCHAR(32) NOT NULL CHECK (component_key IN ('practical_assessment','project_quality','project_defence','individual_contribution','mentor_evaluation'))`
- `weight_pct NUMERIC(5,2) NOT NULL CHECK (weight_pct > 0 AND weight_pct <= 100)`
- `score NUMERIC(5,2) NULL CHECK (score IS NULL OR (score BETWEEN 0 AND 100))` *(NULL means `'unverified'`, never `0`)*
- `component_status VARCHAR(16) NOT NULL CHECK (component_status IN ('scored','unverified'))`
- `carried_forward_from_component_id UUID NULL FK -> evaluation_components(id)` *(if reassessment carried forward `[OPEN-01]`)*
- `rationale TEXT NULL`
- UNIQUE `(evaluation_id, component_key)`.
- CHECK: `(component_status = 'unverified' AND score IS NULL) OR (component_status = 'scored' AND score IS NOT NULL)`.

#### `credentials` `[REQ: Credential]`
- `id UUID PK`, `public_token VARCHAR(64) UNIQUE NOT NULL`
- `candidate_user_id UUID NOT NULL FK -> users(id)`
- `skill_id UUID NOT NULL FK -> skills(id)`
- `evaluation_id UUID NOT NULL UNIQUE FK -> evaluations(id)`
- `status VARCHAR(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked'))`
- `payload_json JSONB NOT NULL` *(canonical public-safe snapshot that was signed)*
- `signature_algorithm VARCHAR(24) NOT NULL DEFAULT 'Ed25519'`
- `signature_b64 TEXT NOT NULL`
- `issued_at TIMESTAMPTZ NOT NULL`
- `revoked_at TIMESTAMPTZ NULL`, `revoked_by UUID NULL FK -> users(id)`, `revocation_reason_code VARCHAR(48) NULL`, `revocation_notes TEXT NULL` *(notes private to admin)*.
- CHECK: `(status = 'active' AND revoked_at IS NULL) OR (status = 'revoked' AND revoked_at IS NOT NULL AND revocation_reason_code IS NOT NULL)`.

---

### 3.6 Jobs, Matching & Applications

#### `jobs` `[REQ: Job]`
- `id UUID PK`, `recruiter_user_id UUID NOT NULL FK -> users(id)`
- `title VARCHAR(160) NOT NULL`, `company_name VARCHAR(160) NOT NULL`, `location VARCHAR(120) NOT NULL`, `employment_type VARCHAR(40) NOT NULL`, `description TEXT NOT NULL`
- `status VARCHAR(24) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','closed'))`
- `published_at TIMESTAMPTZ NULL`, `created_at`, `updated_at`.

#### `job_skill_requirements` `[REQ: JobSkillRequirement]`
- `id UUID PK`, `job_id UUID NOT NULL FK -> jobs(id) ON DELETE CASCADE`, `skill_id UUID NOT NULL FK -> skills(id) ON DELETE RESTRICT`
- `required_score NUMERIC(5,2) NOT NULL CHECK (required_score > 0 AND required_score <= 100)`
- `importance_weight NUMERIC(6,2) NOT NULL CHECK (importance_weight > 0)`
- UNIQUE `(job_id, skill_id)`.

#### `applications` `[REQ: Application]`
- `id UUID PK`, `job_id UUID NOT NULL FK -> jobs(id) ON DELETE RESTRICT`, `candidate_user_id UUID NOT NULL FK -> users(id) ON DELETE RESTRICT`
- `cover_note TEXT NULL`
- `match_snapshot_json JSONB NOT NULL` *(advisory breakdown at submission time)*
- `status VARCHAR(24) NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted','under_review','shortlisted','interview','offered','rejected','withdrawn'))`
- `recruiter_notes TEXT NULL` *(private to owning recruiter)*
- `submitted_at TIMESTAMPTZ NOT NULL`, `updated_at TIMESTAMPTZ NOT NULL`.
- **UNIQUE `(job_id, candidate_user_id)`** — prevents duplicate applications at DB level.

#### `application_evidence_shares` `[SUP]`
Explicit candidate consent controlling which evidence versions and credentials the recruiter can see.
- `id UUID PK`, `application_id UUID NOT NULL FK -> applications(id) ON DELETE CASCADE`
- `evidence_version_id UUID NULL FK -> evidence_versions(id) ON DELETE RESTRICT`
- `credential_id UUID NULL FK -> credentials(id) ON DELETE RESTRICT`
- `shared_at TIMESTAMPTZ NOT NULL`
- CHECK: `num_nonnulls(evidence_version_id, credential_id) = 1`.
- Partial UNIQUE indexes on `(application_id, evidence_version_id)` and `(application_id, credential_id)`.

---

### 3.7 SkillBarter (Sessions, Confirmations, Disputes, Wallet, Ledger)

#### `learning_sessions` `[REQ: LearningSession]`
- `id UUID PK`
- `mode VARCHAR(24) NOT NULL CHECK (mode IN ('credits','direct_exchange'))`
- `learner_user_id UUID NOT NULL FK -> users(id)` *(Party A)*
- `educator_user_id UUID NOT NULL FK -> users(id)` *(Party B)*
- `skill_id UUID NOT NULL FK -> skills(id)` *(skill B teaches A)*
- `exchange_skill_id UUID NULL FK -> skills(id)` *(skill A teaches B; required iff `direct_exchange`)*
- `duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 15 AND duration_minutes <= 240)`
- `scheduled_for TIMESTAMPTZ NULL`
- `status VARCHAR(24) NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','accepted','awaiting_confirmation','completed','declined','cancelled','disputed','resolved'))`
- `topic_notes TEXT NULL`, `created_at`, `updated_at`, `completed_at NULL`, `cancelled_at NULL`.
- CHECK: `learner_user_id <> educator_user_id`.
- CHECK: `(mode = 'direct_exchange' AND exchange_skill_id IS NOT NULL) OR (mode = 'credits' AND exchange_skill_id IS NULL)`.

#### `session_confirmations` `[REQ: SessionConfirmation]`
- `id UUID PK`, `session_id UUID NOT NULL FK -> learning_sessions(id) ON DELETE RESTRICT`, `user_id UUID NOT NULL FK -> users(id)`, `confirmed_at TIMESTAMPTZ NOT NULL`, `notes VARCHAR(500) NULL`.
- UNIQUE `(session_id, user_id)`.

#### `disputes` `[REQ: Dispute]`
- `id UUID PK`, `session_id UUID NOT NULL UNIQUE FK -> learning_sessions(id) ON DELETE RESTRICT`, `opened_by_user_id UUID NOT NULL FK -> users(id)`
- `reason TEXT NOT NULL`
- `status VARCHAR(24) NOT NULL DEFAULT 'open' CHECK (status IN ('open','under_review','resolved'))`
- `resolution_type VARCHAR(24) NULL CHECK (resolution_type IS NULL OR resolution_type IN ('refund_learner','pay_educator','split','direct_exchange_closed'))`
- `learner_refund_minutes INTEGER NULL CHECK (learner_refund_minutes IS NULL OR learner_refund_minutes >= 0)`
- `educator_payout_minutes INTEGER NULL CHECK (educator_payout_minutes IS NULL OR educator_payout_minutes >= 0)`
- `resolved_by_admin_id UUID NULL FK -> users(id)`, `resolution_notes TEXT NULL`, `created_at`, `resolved_at NULL`.

#### `wallets` `[REQ: Wallet]`
- `id UUID PK`, `user_id UUID NOT NULL UNIQUE FK -> users(id) ON DELETE RESTRICT`
- `balance_minutes INTEGER NOT NULL DEFAULT 0 CHECK (balance_minutes >= 0)`
- `reserved_minutes INTEGER NOT NULL DEFAULT 0 CHECK (reserved_minutes >= 0 AND reserved_minutes <= balance_minutes)`
- `updated_at TIMESTAMPTZ NOT NULL`.

#### `ledger_transactions` `[REQ: LedgerTransaction]`
**Append-only** table enforced by PostgreSQL `BEFORE UPDATE OR DELETE` trigger raising an exception.
- `id UUID PK`, `wallet_id UUID NOT NULL FK -> wallets(id) ON DELETE RESTRICT`
- `session_id UUID NULL FK -> learning_sessions(id) ON DELETE RESTRICT`
- `transfer_group_id UUID NOT NULL` *(links paired debit/credit entries)*
- `idempotency_key VARCHAR(160) NOT NULL UNIQUE`
- `tx_type VARCHAR(32) NOT NULL CHECK (tx_type IN ('signup_grant','reservation','reservation_release','settlement_debit','settlement_credit','dispute_refund','dispute_payout'))`
- `delta_minutes INTEGER NOT NULL` *(change to `balance_minutes`; 0 for reserve/release)*
- `reserved_delta_minutes INTEGER NOT NULL DEFAULT 0` *(change to `reserved_minutes`)*
- `balance_after_minutes INTEGER NOT NULL CHECK (balance_after_minutes >= 0)`
- `reserved_after_minutes INTEGER NOT NULL CHECK (reserved_after_minutes >= 0 AND reserved_after_minutes <= balance_after_minutes)`
- `description VARCHAR(255) NOT NULL`, `created_by UUID NULL FK -> users(id)`, `created_at TIMESTAMPTZ NOT NULL`.
- CHECK: `NOT (delta_minutes = 0 AND reserved_delta_minutes = 0)`.

---

### 3.8 Audit Log

#### `audit_logs` `[REQ: AuditLog]`
**Append-only** table enforced by PostgreSQL `BEFORE UPDATE OR DELETE` trigger.
- `id UUID PK`, `actor_user_id UUID NULL FK -> users(id)`, `actor_role_snapshot VARCHAR(64) NULL`
- `action VARCHAR(80) NOT NULL` *(e.g. `identity_review.approved`, `credential.revoked`, `credit.settled`, `evidence.uploaded`)*
- `entity_type VARCHAR(64) NOT NULL`, `entity_id UUID NULL`
- `metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb` *(sanitized — never secrets/raw docs)*
- `request_id VARCHAR(64) NULL`, `ip_address INET NULL`, `created_at TIMESTAMPTZ NOT NULL`.
- Indexes on `(entity_type, entity_id, created_at DESC)` and `(action, created_at DESC)`.

---

## 4. Database Triggers & Key Indexes

1. **Append-only trigger function `forbid_mutation()`** attached `BEFORE UPDATE OR DELETE` on:
   - `evidence_versions`
   - `ledger_transactions`
   - `audit_logs`
2. **Finalized evaluation immutability trigger:** blocks `UPDATE`/`DELETE` on `evaluations` when `OLD.status = 'finalized'`, and blocks `INSERT`/`UPDATE`/`DELETE` on `evaluation_components` referencing a finalized evaluation.
3. **Config immutability trigger:** blocks modifying weight columns of `scoring_config_versions` once inserted.
4. **Performance indexes:**
   - `candidate_skills (skill_id, verification_status, score DESC)` (educator search)
   - `jobs (status, published_at DESC)` (job board)
   - `applications (job_id, status)` (recruiter dashboard)
   - `learning_sessions (educator_user_id, status)`, `learning_sessions (learner_user_id, status)`
   - `ledger_transactions (wallet_id, created_at DESC)`

---

## 5. Seed Data Plan (Synthetic Only)

`python -m app.cli seed` (idempotent; skips/updates safely using deterministic keys) creates clearly synthetic personas (`@skillproof.example`):
- **1 Admin:** `admin@skillproof.example`
- **1 Mentor:** `mentor@skillproof.example`
- **1 Approved Recruiter** (`recruiter@skillproof.example`) + **1 Pending Recruiter** (`pending.recruiter@skillproof.example`)
- **3 Candidates:**
  - `maya.patel@skillproof.example` — Email verified, Identity approved; React verified `85` (coverage `85%`), SQL verified `45` (coverage `70%`), REST APIs `unverified` (no components). Mirrors the exact gap report example in the brief!
  - `arjun.nair@skillproof.example` — Email verified, Identity approved; SQL verified `82` (coverage `100%`) -> **eligible Peer Educator for SQL**, wallet `120 min`, opted in to teach.
  - `lina.chen@skillproof.example` — Fresh candidate (`120 min` wallet), email verified, identity pending, ready for demo walkthrough.
- **6 Skills:** `react`, `sql`, `rest-apis`, `python`, `typescript`, `docker`.
- **1 Active Scoring Config v1:** `30 / 25 / 20 / 15 / 10`, min verified coverage `55%`, min teaching score `70`.
- **Practical Assessments** for each seeded skill (MCQs + mentor-graded task prompt).
- **2 Published Jobs:** e.g., *"Junior Full-Stack Engineer"* requiring React (`75`, w=`3`), SQL (`70`, w=`3`), REST APIs (`70`, w=`2`) — immediately demonstrating `Meets` / `Find Educator` / `Complete Assessment` for Maya!
- **1 Active Credential** (signed with dev Ed25519 key) for Arjun's SQL skill + **1 Revoked Credential** demo token for public verification testing.
