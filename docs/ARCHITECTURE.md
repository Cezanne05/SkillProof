# SkillProof — System Architecture

**Status:** Approved (2026-12-23)  
**Style:** Modular Monolith (FastAPI + Next.js App Router + PostgreSQL 16 + Private File Storage + Optional Ollama)

---

## 1. Architectural Overview

```mermaid
flowchart TB
    Browser["Browser (Desktop & Mobile)"]
    Next["Next.js App Router Frontend (Port 3000)\nSSR + Client UI + /api/v1 Same-Origin Rewrite"]
    API["FastAPI Modular Monolith (Port 8000)\nAuthZ, Scoring, Verification, Signing, Ledger"]
    PG["PostgreSQL 16 (Port 5432)\nSingle Source of Truth + Constraints + Audit"]
    FS["Private File Storage\n(Outside Web Root, UUID Object Keys)"]
    Ollama["Ollama Local LLM (Optional, Port 11434)\nAdvisory Defence Qs & Feedback Drafts"]
    Mail["Dev Email Sender\n(Console Output; Pluggable Interface)"]

    Browser --> Next
    Next -->|"HTTP JSON + Cookies + CSRF"| API
    API --> PG
    API --> FS
    API -.->|"Optional, Timeout & Fallback"| Ollama
    API --> Mail
```

### 1.1 Key Design Principles

- **Backend is the sole authority:** All authorization, role checks, object-ownership checks, scoring math, coverage calculation, verification transitions, credential signing, match/gap math, and credit ledger transactions run strictly in FastAPI + PostgreSQL. The frontend is a thin presentation layer.
- **Same-origin browser cookies:** Next.js proxies `/api/v1/*` requests to FastAPI (`http://backend:8000/api/v1/*` in Compose or `http://127.0.0.1:8000/api/v1/*` locally). This keeps `HttpOnly` `SameSite=Lax` cookies first-party without permissive CORS.
- **Zero paid services:** Console email in dev, local filesystem behind a `StorageBackend` protocol, local PostgreSQL, optional local Ollama.
- **Strict prohibitions:**
  - **No blockchain** of any kind (`ProofChain` uses immutable DB rows + SHA-256 checksums + Ed25519 signed credentials).
  - **No untrusted code execution** on the backend or frontend servers.
  - **No automated hiring decisions** (matching is advisory only).

---

## 2. Backend Module Boundaries (`backend/app/`)

Modular monolith organized by domain boundary. Cross-module communication goes through service functions (no cross-module direct table mutation bypassing domain invariants).

| Module / Package | Responsibility | Owns Tables |
| --- | --- | --- |
| `core/` | Settings (Pydantic Settings), DB engine/session, exceptions, logging, request ID middleware, security helpers (Argon2id, CSRF, cookies, Ed25519), rate limiter | — |
| `modules/accounts/` | Registration, email verification, login, logout, sessions, password reset, roles, recruiter approval state | `users`, `roles`, `user_roles`, `user_sessions`, `auth_tokens` |
| `modules/identity/` | Identity review submission (college email or document), manual admin review, 90-day retention purge | `identity_reviews` |
| `modules/proofchain/` | Projects, immutable evidence versions, SHA-256 hashing, integrity re-check, workflow state transitions, mentor assignments | `projects`, `evidence_versions`, `mentor_assignments` |
| `modules/assessments/` | Skill catalog, provisional scoring config versions, practical assessment question sets + task submission, evaluations & components, scoring engine | `skills`, `scoring_config_versions`, `assessments`, `assessment_attempts`, `evaluations`, `evaluation_components` |
| `modules/passport/` | Candidate profile, `candidate_skills` materialization, longitudinal Passport read model | `candidate_profiles`, `candidate_skills` |
| `modules/credentials/` | Ed25519 credential signing, issuance, public verification payload (no private data), admin revocation | `credentials` |
| `modules/jobs/` | Recruiter job publishing, weighted skill requirements, advisory matching formula, skill gap report generator, applications, explicit evidence sharing | `jobs`, `job_skill_requirements`, `applications`, `application_evidence_shares` |
| `modules/skillbarter/` | Teaching eligibility (>= 70 verified), educator search, session requests, direct exchange vs credit reservation, dual confirmation, cancellation, disputes, atomic append-only ledger | `learning_sessions`, `session_confirmations`, `disputes`, `wallets`, `ledger_transactions` |
| `modules/ai_assist/` | Optional Ollama HTTP client with timeout, prompt sanitizer (no PII), graceful fallback when offline | — |
| `modules/audit/` | Append-only audit writer & admin read query | `audit_logs` |
| `infra/storage.py` | `StorageBackend` Protocol + `LocalPrivateStorage` implementation (path traversal protection, atomic write, SHA-256 stream compute, delete) | — |
| `infra/email.py` | `EmailSender` Protocol + `ConsoleEmailSender` (dev) | — |
| `cli.py` | Management commands: `seed`, `purge-expired-identity-docs`, `verify-backup-integrity`, `generate-signing-keys` | — |

---

## 3. Frontend Architecture (`frontend/src/`)

Next.js App Router (TypeScript strict mode, Tailwind CSS):

- `src/app/`
  - `(public)/` — `/`, `/credentials/[token]`
  - `(auth)/` — `/auth/login`, `/auth/register`, `/auth/verify-email`, `/auth/forgot-password`, `/auth/reset-password`
  - `(app)/` — authenticated layout with role-specific sidebar & session loader
    - `dashboard/`, `passport/`, `projects/`, `assessments/`, `jobs/`, `applications/`, `educators/`, `sessions/`, `wallet/`, `profile/`
    - `recruiter/` (role guard UI + server API enforces authority)
    - `mentor/`
    - `admin/`
- `src/components/` — design-system primitives (`CompetencyReadout`, `AccountStatusStrip`, `HashDisclaimer`, `StatusPill`, `DataTable`, `EmptyState`, `ErrorBanner`, `LoadingSkeleton`, `Modal`, `AiAdvisoryPanel`).
- `src/lib/` — typed API client (automatically attaches `X-CSRF-Token` on unsafe methods, parses structured errors), formatters (`formatMinutesAsHours`, `formatShaShort`), role helpers.

Note: Frontend route checks are purely for UX; **every security decision is enforced by FastAPI**.

---

## 4. Core Technical Workflows

### 4.1 Evidence Upload & Integrity (ProofChain)

1. Candidate uploads multipart file to `POST /api/v1/projects/{project_id}/evidence`.
2. FastAPI validates: authenticated user owns project, project state accepts uploads (`draft` or `revision_requested`), file size <= 20 MB (enforced while streaming chunks, never buffering unbounded memory), extension AND magic bytes match allow-list.
3. File bytes stream through SHA-256 hasher to a temporary file inside `PRIVATE_STORAGE_ROOT/evidence/<uuid>.bin` (outside web root).
4. Inside one PostgreSQL transaction: lock `projects` row (`FOR UPDATE`), compute `next_version = max(version_number) + 1`, insert immutable `evidence_versions` row, commit. If DB insert fails, unlink the staged file.
5. Download endpoint (`GET /api/v1/evidence/{id}/download`) verifies caller is either: (a) project owner, (b) assigned mentor, (c) admin, or (d) recruiter whose **own job** has an application where the candidate **explicitly shared** that `evidence_version_id`. Streams file with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.
6. Integrity check recomputes SHA-256 of the file on disk and compares using `hmac.compare_digest` against `evidence_versions.sha256_hash`.

### 4.2 Scoring Engine (SkillProof Core)

Pure deterministic function in `modules/assessments/scoring.py`:

```python
# Component keys: practical_assessment, project_quality, project_defence,
#                 individual_contribution, mentor_evaluation
# weights loaded from ScoringConfigVersion (sum = 1.00 or 100)

present = [c for c in components if c.score is not None]
coverage_weight = sum(weights[c.component_key] for c in present)
coverage_pct = (coverage_weight / total_weight) * 100
weighted_score = (
    sum(weights[c.component_key] * c.score for c in present) / coverage_weight
    if coverage_weight > 0 else None
)
has_practical = any(c.component_key == "practical_assessment" for c in present)
is_verified = has_practical and len(present) >= 2 and coverage_pct >= config.min_verified_coverage_pct
```

- Uses `Decimal` arithmetic (`ROUND_HALF_UP` to integer or 2 decimal places — configured cleanly) to avoid float drift.
- Missing components are **never** coerced to `0`.
- Recomputing `candidate_skills` updates a single current-snapshot row per `(user_id, skill_id)` while preserving all historical `evaluations`.

### 4.3 Credential Signing (Ed25519)

- Canonical JSON payload (sorted keys, UTF-8, no extra whitespace):
  `{ credential_id, public_token, skill_slug, holder_alias, verification_status, score, coverage_pct, scoring_config_version, issued_at, issuer }`
- Signed using Ed25519 private key loaded from `CREDENTIAL_SIGNING_PRIVATE_KEY_PATH` (or base64 env var; generated locally via CLI, never committed to git).
- Verification endpoint loads public key, verifies signature against canonical payload, checks DB status (`active` vs `revoked`), returns public-safe payload.
- Revocation marks `status = 'revoked'`, `revoked_at`, `revoked_by`, `revocation_reason_code`, writes `audit_logs`. It never mutates the original signed payload so audit proof remains intact.

### 4.4 Atomic, Idempotent Credit Settlement (SkillBarter)

- All balances and ledger deltas are **integer minutes**.
- **Invariant:** `wallets.balance_minutes == SUM(ledger_transactions.delta_minutes WHERE wallet_id = wallets.id)` for settled transactions; `reserved_minutes` equals the sum of active reservations on unclosed credit sessions for that learner wallet.
- Every state change affecting wallets runs inside a single PostgreSQL transaction:
  1. Check `idempotency_key` unique table/column first; if already processed, return the stored result (no duplicate settlement).
  2. Lock involved `wallets` rows in **ascending `wallet.id` order** (`SELECT ... FOR UPDATE`) to eliminate deadlocks.
  3. On **booking reservation**: verify `balance_minutes - reserved_minutes >= duration_minutes`; increment `reserved_minutes`; append `reservation` ledger event (`delta_minutes = 0`, `reserved_delta_minutes = +duration_minutes`).
  4. On **dual confirmation completion** (second party confirms): verify both `SessionConfirmation` rows exist and session is still `accepted`/`awaiting_confirmation`; decrement learner `reserved_minutes` and `balance_minutes` by `duration_minutes`; increment educator `balance_minutes` by `duration_minutes`; append **two** `ledger_transactions` rows (`settlement_debit` `-D`, `settlement_credit` `+D`) sharing the same `transfer_group_id` and deterministic `idempotency_key` (`session:{id}:settle:debit` / `:credit`); mark session `completed`.
  5. On **cancellation**: decrement learner `reserved_minutes` by `duration_minutes`; append `reservation_release` entry; mark session `cancelled`.
  6. On **direct exchange**: `mode = 'direct_exchange'`, zero wallet locks, zero ledger movements.
- DB `CHECK` constraints enforce `balance_minutes >= 0`, `reserved_minutes >= 0`, `reserved_minutes <= balance_minutes` as a hard backstop.

### 4.5 Optional Ollama Integration

- Configured via `OLLAMA_ENABLED=false` (default `false` in CI/dev until installed), `OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=llama3.2:3b` (example).
- Strict HTTP timeout (e.g., 15s), single retry = 0 (fail fast to manual UX).
- Strips PII (email, full name, identity docs, public tokens) before constructing prompt; sends only skill name, anonymized project summary, rubric criteria, and assessment task prompt.
- Response tagged `ai_generated = true`, `advisory_only = true`. Never directly writes to `evaluation_components`.

---

## 5. Security Architecture

| Layer | Control |
| --- | --- |
| **Passwords** | Argon2id via `argon2-cffi` (min recommended OWASP parameters; never logged). |
| **Sessions** | Opaque 256-bit random token -> store SHA-256 hash in `user_sessions`; cookie carries raw token (`HttpOnly`, `SameSite=Lax`, `Secure` controlled by `SESSION_COOKIE_SECURE`). Instant revocation on logout, password reset, or admin suspend. |
| **CSRF** | Synchronizer token bound to `user_sessions.csrf_token_hash`, exposed via `GET /api/v1/auth/me` or readable endpoint, required as `X-CSRF-Token` on all `POST`/`PUT`/`PATCH`/`DELETE` requests, plus `Origin`/`Referer` host verification. |
| **Rate Limiting** | Sliding/fixed window rate limiter on auth & public verification endpoints (`429 Retry-After`). Implemented behind a protocol with PostgreSQL-backed counter option so limits survive worker restarts without adding Redis. |
| **AuthZ / IDOR** | FastAPI dependencies enforce `require_authenticated`, `require_email_verified`, `require_roles(...)`; service queries explicitly scope every record by owner/assignment/shared-application join. Private resources return `404` or `403` without leaking sensitive fields. |
| **Uploads** | Max 20 MB evidence / 10 MB identity doc, allow-listed extensions + magic-byte MIME check (`python-magic` or pure-Python signature validator), random UUID filename on disk, stored outside web root, no execution bit, served with `attachment` + `nosniff`. |
| **SQL & XSS** | SQLAlchemy parameterized queries only. React auto-escaping; zero `dangerouslySetInnerHTML`. Strict CSP headers configured in Next.js. |
| **Secrets** | `.env` gitignored; `.env.example` holds safe placeholders only. Signing keys excluded from repo. |
| **Audit** | Append-only `audit_logs` enforced by DB trigger; captures actor, role snapshot, action, entity type/ID, sanitized JSON details, timestamp, request ID. |

---

## 6. Operational Concerns

### 6.1 Retention Job (90-Day Identity Documents)
- CLI command `python -m app.cli purge-expired-identity-docs [--dry-run]`.
- Finds `identity_reviews` where `decision IN ('approved', 'rejected')`, `decided_at <= now() - interval '90 days'`, and `document_storage_key IS NOT NULL`.
- Deletes file from private storage, sets `document_storage_key = NULL`, `document_deleted_at = now()`, writes `audit_logs` entry (`identity_document_purged`). Keeps decision history intact.
- Can be triggered manually from Admin Console or scheduled externally (e.g., cron / Windows Task Scheduler).

### 6.2 Backup & Recovery
- Script `scripts/backup.ps1` (and `.sh` for Docker/Linux): dumps PostgreSQL with `pg_dump -Fc`, archives `PRIVATE_STORAGE_ROOT`, outputs SHA-256 manifest.
- Script `scripts/restore.ps1` (and `.sh`): restores into target database, extracts storage files, runs integrity checks comparing row counts, ledger reconciliation sum, and stored evidence SHA-256 hashes.

### 6.3 Observability
- Structured JSON logs with `request_id` correlation.
- `GET /api/v1/health` (liveness) and `GET /api/v1/ready` (DB connectivity + storage writability + optional Ollama status `ok|offline|disabled`).
- Zero telemetry sent externally.
