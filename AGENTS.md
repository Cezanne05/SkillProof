# AGENTS.md — SkillProof Operating Instructions

This file governs all coding agents working in `C:\Users\cezan\.gemini\antigravity\scratch\skillproof`.

## 1. Source of Truth & Change Control

Read these approved documents before making changes:
1. `docs/PRD.md` — scope, functional requirements, open decisions
2. `docs/DESIGN.md` — UI tokens, components, 15 screens, accessibility
3. `docs/ARCHITECTURE.md` — modular monolith boundaries, security, signing, ledger, Ollama
4. `docs/DATABASE.md` — schema, constraints, triggers, immutability invariants
5. `docs/API.md` — `/api/v1` contracts, CSRF, idempotency, error envelope
6. `docs/IMPLEMENTATION_PLAN.md` — vertical slices & DoD traceability
7. `docs/PROJECT_SETUP.md` — environment, VS Code setup, `.env.example`

**Rule:** Do **not** start feature implementation until the user approves these documents. Do **not** make unrelated edits or silently alter business rules — stop and ask when encountering an ambiguity or conflict.

## 2. Hard Product & Security Non-Negotiables

- **NO blockchain:** `ProofChain` uses immutable PostgreSQL rows, SHA-256 file hashes, and Ed25519 signed credentials. Never add Web3, smart contracts, tokens, or DLT.
- **NO paid services:** No paid APIs, cloud storage, or SaaS email/LLM providers.
- **NO untrusted code execution:** Practical assessments are question sets + written/uploaded tasks graded by mentors. Never `exec`, `eval`, or run candidate code on the server.
- **NO automated hiring decisions:** Job matching is advisory only. Never auto-reject, auto-filter, or hide candidates. Candidates may apply even with gaps.
- **Three separate verification statuses:** Never merge account ownership (`users.email_verified_at`), identity review (`identity_reviews.status`), and skill verification (`candidate_skills.verification_status`) into a single `verified` flag.
- **Distinct competency readout:** Always render **score**, **coverage**, and **verification status** separately. Missing components are `unverified`, never `0`. Unverified skills in job matching add `0` and are labelled `Unverified`, never `Failed`.
- **SHA-256 disclaimer:** Always state in evidence UI that the hash detects file changes after upload and does not prove authorship.
- **Backend owns truth:** Authorization, RBAC, object ownership, scoring math, coverage, verification status, credential signing, match/gap calculations, and credit ledger transactions live strictly in FastAPI + PostgreSQL.
- **Privacy & synthetic data:** Identity documents are private (never on public pages or to recruiters) and scheduled for deletion 90 days after decision. Use **synthetic people only** in seeds, tests, and evaluation fixtures.
- **Sessions never alter scores:** Only a finalized evaluation (new assessment or approved project evidence) changes a skill score.

## 3. Architecture & Coding Conventions

- **Backend (`backend/`):** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (typed), Alembic, PostgreSQL 16 (`psycopg`), Argon2id (`argon2-cffi`), Ed25519 (`cryptography`), `Decimal` for all scoring/matching arithmetic.
  - All state-changing API routes require session cookie + `X-CSRF-Token` + explicit server-side role & ownership checks.
  - File storage goes strictly through `StorageBackend` (local private dir outside web root, UUID keys, magic-byte + extension + size cap, `attachment` + `nosniff`).
  - Credit balances & deltas are **integer minutes**. Always lock wallets in ascending `wallet.id` order (`SELECT ... FOR UPDATE`), enforce `idempotency_key`, and write append-only `ledger_transactions`.
  - Never modify or delete rows in `evidence_versions`, `ledger_transactions`, `audit_logs`, or finalized `evaluations`.
  - Never edit an already-applied Alembic migration; create a new migration.
  - Ollama calls must be optional, PII-free, timeout-bounded, and fail gracefully to manual review.
- **Frontend (`frontend/`):** Next.js App Router, React, TypeScript (`strict: true`), Tailwind CSS.
  - Proxy `/api/v1/*` same-origin through Next.js rewrites.
  - Every major workflow must implement **loading**, **empty**, and **error** states.
  - Maintain WCAG 2.1 AA: keyboard access, focus rings, semantic HTML, contrast, never color alone, mobile responsive (`375px` no overflow).
  - Never use `dangerouslySetInnerHTML`.
- **Windows / PowerShell:** Use `npm.cmd` (since `npm.ps1` may be blocked by PowerShell ExecutionPolicy) and Python venv executables inside `backend\.venv\Scripts\`. Use LF endings in `.sh`/source files.

## 4. Slice Workflow & Honesty Rules

1. Implement one vertical slice at a time per `docs/IMPLEMENTATION_PLAN.md`.
2. Write/update automated tests alongside the slice (use real PostgreSQL for DB constraints, triggers, and concurrency tests).
3. Run the actual tests, builds, and checks for that slice.
4. Report **real command output** — never invent metrics, never claim something works unless you executed it, and explicitly state anything you could not run (e.g., if Docker/Postgres/Ollama is unavailable).
5. Provide exact copy-paste commands so the user can run and test the slice in VS Code.
6. Never commit `.env`, `keys/`, `storage/`, or real personal data.
