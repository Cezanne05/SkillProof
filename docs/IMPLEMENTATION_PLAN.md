# SkillProof — Implementation Plan (Vertical Slices)

**Status:** Approved (2026-12-23)  
**Execution Principle:** Small vertical slices across Phases 1–4. Each slice is runnable and tested before starting the next. No feature code is written until the documentation set is approved.

---

## Phase 1: Foundation, Database, Setup, Auth & Roles

### Slice 1 — Workspace Scaffold, Docker Compose, DB & Health Check
- **Goal:** Runnable skeleton in VS Code with PostgreSQL 16, Alembic baseline, FastAPI health/readiness endpoints, Next.js App Router light-canvas shell, `.env.example`, and `.vscode/` configs.
- **Deliverables:** `backend/`, `frontend/`, `docker-compose.yml`, `.env.example`, `.vscode/` (`extensions.json`, `settings.json`, `tasks.json`, `launch.json`), `scripts/`, `README.md` stub.
- **Tests:** pytest hits `/api/v1/health` & `/api/v1/ready`; frontend builds (`npm.cmd run build`) and renders Landing page (`/`).

### Slice 2 — Accounts, Roles, Sessions, CSRF & Rate Limits
- **Goal:** Register (with 18+ checkbox, candidate vs pending recruiter), console email verification, Argon2id login/logout, password reset, server-side cookie sessions, CSRF middleware, rate limiter, initial wallet grant (`120 min` append-only `signup_grant` ledger row), and synthetic seed command.
- **DB:** `users`, `roles`, `user_roles`, `user_sessions`, `auth_tokens`, `rate_limit_buckets`, `candidate_profiles`, `wallets`, `ledger_transactions`, `audit_logs` + append-only triggers.
- **UI:** Auth pages (`/auth/*`), role-specific shell, Candidate Dashboard skeleton with **Three-Status Account Strip**.
- **Tests:** pytest for registration, 18+ check, duplicate email, email verify, login/logout session revocation, CSRF failure rejection, rate limit 429, password reset revoking old sessions, pending recruiter blocked from recruiter endpoints.

---

## Phase 2: Identity Review, Projects, Evidence, Assessments & Passport

### Slice 3 — Private Storage Interface & Identity Review (ProofChain)
- **Goal:** `StorageBackend` local private storage outside web root, magic-byte validation, college email + institutional document manual review workflow, Admin Identity Review queue, and 90-day retention purge CLI (`--dry-run` + execute).
- **DB:** `identity_reviews`.
- **UI:** Profile / Identity submission page + Admin Identity Review queue with private doc download & purge trigger.
- **Tests:** Unauthorized access to another user's identity doc (404/403); disallowed MIME/magic bytes rejected (415); oversized file rejected (413); admin approve/reject updates `identity_review_status` without touching `email_verified_at`; 90-day purge deletes bytes + logs audit entry while preserving decision record.

### Slice 4 — Projects, Immutable Evidence Versions & SHA-256 Integrity (ProofChain)
- **Goal:** Create projects, declare individual contribution, tag skill(s), upload evidence (max 20 MB, allow-listed, sequential immutable `version_number`, server-computed SHA-256), integrity re-check endpoint, authorized download, submit project for mentor review.
- **DB:** `skills`, `projects`, `project_skills`, `evidence_versions` (+ immutability trigger), `mentor_assignments`.
- **UI:** `/projects`, `/projects/new`, `/projects/[id]` with **Hash Disclaimer Banner**, version history, verify integrity button, upload/loading/empty/error states.
- **Tests:** Upload creates v1 then v2; DB trigger blocks UPDATE/DELETE on `evidence_versions`; modifying a file on disk causes `verify-integrity` to return `matches: false`; unauthorized user cannot download private evidence; 20 MB limit enforced.

### Slice 5 — Practical Assessments & Versioned Scoring Engine (SkillProof Core)
- **Goal:** Provisional scoring config (`30/25/20/15/10`, min coverage `55%`, teaching threshold `70`), practical assessments (question set + written/artifact task, **zero code execution**), scoring engine unit tests covering every partial/missing/boundary case (`Decimal` math).
- **DB:** `scoring_config_versions`, `assessments`, `assessment_attempts`, `evaluations`, `evaluation_components`, `candidate_skills`.
- **UI:** `/assessments`, `/assessments/[skillSlug]`, Admin Scoring Config tab.
- **Tests:** Missing component stays `unverified` (never `0`); practical (30%) + defence (20%) = 50% stays `unverified`; practical (30%) + project quality (25%) = 55% becomes `verified`; project components without practical stay `unverified`; config sum != 100 rejected by DB check constraint.

### Slice 6 — Mentor Review Queue, Optional Ollama Advisory & Evaluation Finalization
- **Goal:** Mentor workspace for assigned projects & practical attempts, rubric scoring (`0–100` or `unverified`), optional Ollama advisory adapter (defence questions + feedback draft, offline-safe fallback), `approve` / `request_revision` / `reject`, atomic evaluation finalization updating `candidate_skills` and project status.
- **UI:** `/mentor`, `/mentor/reviews/[id]` with live Score / Coverage / Verification preview & **AI Advisory Panel** clearly labelled draft-only.
- **Tests:** Unassigned mentor denied (403/404); Ollama offline returns `available: false` without failing review; finalized evaluation immutable via DB trigger; `revision_requested` enables uploading v2 and resubmitting.

### Slice 7 — Digital Skill Passport & Signed Credentials (Public Check + Revocation)
- **Goal:** Ed25519 credential signing & issuance on verified evaluation finalization, public verification page (`/credentials/[token]`) with zero private data, Admin revocation, full Digital Skill Passport view with evaluation history & shareable link.
- **DB:** `credentials`.
- **UI:** `/passport` (Three-Part Competency Readout everywhere), `/credentials/[token]`, Admin Credentials tab.
- **Tests:** Signature valid check passes on active credential; tampering `payload_json` fails signature verify; admin revocation immediately flips public page to `revoked` with audit log; public payload contains zero private fields (`email`, `full_name`, docs, files, mentor notes).

---

## Phase 3: Jobs, Matching, Gaps & SkillBarter

### Slice 8 — Recruiter Jobs, Advisory Matching, Gap Reports & Applications
- **Goal:** Admin recruiter approval queue, recruiter job publishing with weighted skill requirements, advisory matching formula & gap report (`meets` / `find_educator` / `complete_assessment` / `submit_project_evidence`), candidate application (even with gaps) with explicit evidence/credential sharing, recruiter applicants view strictly scoped to own jobs & shared items, manual status updates.
- **DB:** `jobs`, `job_skill_requirements`, `applications` (`UNIQUE (job_id, candidate_user_id)`), `application_evidence_shares`.
- **UI:** `/jobs`, `/jobs/[id]`, `/jobs/[id]/gap-report`, `/applications`, `/recruiter` (+ job builder & applicants view), Admin Recruiter Approvals tab.
- **Tests:** Unverified skill adds `0` and displays `Unverified` (not `Failed`); exact `Decimal` match verification; duplicate application returns `409`; Recruiter B denied access to Recruiter A's job/applicants; Recruiter A denied unshared evidence version; pending recruiter blocked from publishing.

### Slice 9 — SkillBarter Educator Search, Direct Exchange & Booking Reservations
- **Goal:** Peer educator search (`verified` score >= 70 + accepting learners), direct exchange requests (no credits move), time-credit session requests (integer minutes 15–240, atomic escrow reservation), accept/decline/cancel releasing reservation.
- **DB:** `learning_sessions`, `session_confirmations`, `disputes` (schema added here or Slice 10).
- **UI:** `/educators` (pre-filtered from gap report), `/sessions`, `/sessions/[id]`, `/wallet` (balance / reserved / available + append-only ledger).
- **Tests:** Candidate with score 69 or unverified excluded from educators; booking with insufficient available minutes rejected (409); self-booking rejected (DB check); direct exchange writes zero ledger rows; cancellation releases reservation cleanly.

### Slice 10 — Dual Confirmation, Atomic Idempotent Settlement & Disputes
- **Goal:** Both-party confirmation triggering atomic debit+credit settlement, duplicate/concurrent settlement safety (`SELECT ... FOR UPDATE` ascending wallet order + `idempotency_key`), dispute opening & Admin resolution (`refund_learner`, `pay_educator`, `split`, `direct_exchange_closed`). Confirm session never alters `candidate_skills`.
- **UI:** Confirmation steppers, dispute form, Admin Disputes tab, live Wallet & Ledger updates.
- **Tests:** Parallel threaded/async settlement test (10 concurrent confirm requests -> exactly 1 debit & 1 credit, no negative balance, ledger sum matches wallet balance); double-spend parallel booking test (balance 120, two concurrent 90-min bookings -> exactly 1 succeeds); dispute resolution atomic & audited; DB trigger blocks UPDATE/DELETE on `ledger_transactions` and `audit_logs`; skill score unchanged after completed session.

---

## Phase 4: Reassessment, E2E, Security, Accessibility, Recovery & Evaluation

### Slice 11 — Reassessment Flow & Full Core Journey Integration
- **Goal:** Reassess after completing SkillBarter session (applying `[OPEN-01]` component carry-forward), preserve previous evaluation in Passport timeline, refresh match & gap report, apply to target job.
- **Tests:** Full Playwright E2E acceptance test executing the entire Section 3 journey with persisted PostgreSQL data (`register -> verify -> project -> assessment -> mentor review -> passport -> credential -> job gap -> educator session -> dual confirm -> reassess -> passport updated -> apply`).

### Slice 12 — Security Hardening, Accessibility Audit & Responsive Sweep
- **Goal:** Cross-cutting IDOR/RBAC matrix tests across all routes, CSP/security header checks, Playwright + axe-core checks on key screens, keyboard-only smoke test, mobile `375px` overflow check.
- **Tests:** `backend/tests/test_security_matrix.py`, `frontend/tests/e2e/a11y.spec.ts`.

### Slice 13 — Backup/Restore Recovery & Pilot Evaluation Artifacts
- **Goal:** Verified `backup`/`restore` scripts tested against a fresh database + storage copy; evaluation script comparing evidence-based matching vs. resume keyword baseline on committed synthetic profiles with synthetic independently labelled relevance fixtures; before/after learning assessment template.
- **Deliverables:** `scripts/backup.ps1` (+ `.sh`), `scripts/restore.ps1` (+ `.sh`), `eval/compare_matching.py`, `eval/data/synthetic_relevance_labels.json`, `eval/templates/before_after_assessment.md`, `eval/README.md`.
- **Tests:** Backup -> wipe temp DB -> restore -> verify row counts, ledger reconciliation, and evidence SHA-256 hashes. Run `eval/compare_matching.py` and document real output (explicitly labelled synthetic).

### Slice 14 — Final README, Demo Script & Polish
- **Goal:** Complete `README.md` with VS Code setup instructions, demo accounts table (all 5 roles), step-by-step live demo script, troubleshooting, and final honest test-run report summarizing exact commands and results.

---

## Definition of Done Traceability Matrix

| DoD Requirement | Slice | Automated Test / Artifact |
| --- | --- | --- |
| Full Section 3 journey persisted | 11 | `frontend/tests/e2e/core-journey.spec.ts` |
| Unauthorized access (RBAC + IDOR) | 2, 3, 4, 6, 8, 12 | `backend/tests/test_security_matrix.py` |
| Evidence change detection | 4 | `backend/tests/test_evidence_integrity.py` |
| Duplicate applications | 8 | `backend/tests/test_jobs_applications.py` |
| Concurrent credit settlement & double spend | 10 | `backend/tests/test_skillbarter_concurrency.py` |
| Credential revocation | 7 | `backend/tests/test_credentials.py` |
| Accessibility | 12 | `frontend/tests/e2e/a11y.spec.ts` |
| Recovery from backup | 13 | `scripts/test_backup_restore.*` |
| Evaluation script (evidence vs keyword baseline) | 13 | `eval/compare_matching.py` |
| Before/after learning assessment template | 13 | `eval/templates/before_after_assessment.md` |
| README + demo accounts + demo script | 14 | `README.md` |

---

## Key Risks & Mitigations

| Risk | Mitigation |
| --- | --- |
| Docker / PostgreSQL / Ollama not currently installed on Windows host | Clearly documented in `PROJECT_SETUP.md`; Docker Compose remains `[DEFAULT]` while native PostgreSQL 16 + VS Code Tasks path is also documented. Ollama defaults off (`OLLAMA_ENABLED=false`). |
| Windows PowerShell blocks `npm.ps1` | Document `npm.cmd` and safe per-user `RemoteSigned` option; VS Code tasks invoke `npm.cmd` on Windows. |
| Node `v26.15.1` compatibility with Next.js / Playwright | Pin Node 22 LTS in Dockerfile; verify native Next.js install during Slice 1 and alert user if Node 26 hits any native dependency issues. |
| Race conditions in wallet settlement tests | Use PostgreSQL real connections (not SQLite!) with `ThreadPoolExecutor` / `asyncio.gather` testing parallel DB transactions and `SELECT ... FOR UPDATE`. |
| Flaky Playwright tests | Seed isolated accounts per spec or reset DB between runs; wait on explicit accessible roles/headings, never arbitrary sleeps. |

---

## Exit Criteria for Every Slice

1. Code matches approved `docs/` (any change requires explicit approval + doc update).
2. Alembic migrations run cleanly forward (and downgrade tested on dev DB where applicable).
3. All relevant pytest / build / Playwright tests executed and **actual output reported**.
4. User given exact copy-paste commands to run and inspect the slice in VS Code.
