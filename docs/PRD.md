# SkillProof — Product Requirements Document (PRD)

**Status:** Approved (2026-12-23) — OPEN-01..OPEN-13 defaults approved; OPEN-10 resolved to Docker Desktop + Compose (Ollama disabled initially)  
**Target Workspace:** `C:\Users\cezan\.gemini\antigravity\scratch\skillproof`  
**Version:** 0.1.0  
**Last Updated:** 2026-12-23

> Items marked `[DEFAULT]` adopt the provisional defaults specified in the project brief.  
> Items marked `[OPEN]` require confirmation before feature implementation begins (consolidated in Section 10).

---

## 1. Purpose & Problem Statement

Students and early-career IT professionals struggle to prove practical skills beyond resume keywords. Recruiters must run costly manual screening to separate claimed skills from demonstrated competence. Candidates lack actionable clarity on what specific skill gaps block them from target roles and lack affordable ways to learn from verified peers.

**SkillProof** is an evidence-based recruitment and peer-learning web platform that connects practical proof, competency evaluation, advisory job matching, and affordable peer education in one modular monolith with a single account system and PostgreSQL database.

### 1.1 Naming Clarification (Product vs. Modules)

To avoid confusion between the overall product and its internal modules:

| Name | Scope | Notes |
| --- | --- | --- |
| **SkillProof (Product)** | Entire web application | One account system, one database, modular monolith. |
| **ProofChain (Module)** | Identity review, projects, immutable evidence versions, verification history | **Not a blockchain.** Do not add any blockchain, DLT, tokens, or on-chain storage. |
| **SkillProof Core (Module)** | Assessments, evaluations, competency scoring, job matching, skill-gap reports | Feeds Passport and informs SkillBarter teaching eligibility. |
| **SkillBarter (Module)** | Peer educator discovery, direct skill exchange, time-credit sessions, disputes, wallet/ledger | Never directly modifies competency scores. |
| **Digital Skill Passport (View/Aggregate)** | Longitudinal evidence, evaluation, credential, and competency history | Read model fed by ProofChain, SkillProof Core, and SkillBarter history (sessions shown as learning activity only, never score changes). |

---

## 2. Target Users & Roles

| Role | Description | Key Capabilities |
| --- | --- | --- |
| **Candidate** | Student or early-career IT professional (18+ `[DEFAULT]`) | Profile, projects, immutable evidence uploads, practical assessments, Passport, job browsing, match & gap reports, job applications (even with gaps), learning requests, wallet & ledger. |
| **Peer Educator** | A Candidate who meets the teaching threshold in at least one skill (verified score >= 70 `[DEFAULT]`) | Listed in educator search for qualifying skills; accepts/declines session requests; confirms completion; earns time credits or performs direct exchange. Not a separate account. |
| **Recruiter** | Hiring representative (requires Admin approval before publishing/reviewing) | Publishes jobs with weighted skill requirements; views applicants **only** for their own jobs; views **only** evidence/credentials explicitly shared by each applicant; manually updates application status. |
| **Mentor** | Qualified reviewer assigned to candidate submissions | Reviews assigned projects, evidence versions, and practical assessment tasks; conducts project defence; uses rubric to score components; uses optional AI drafts; finalizes evaluations. |
| **Administrator** | Platform operator | Performs manual identity reviews; approves/suspends recruiters; assigns mentors (if not auto-routed); resolves SkillBarter disputes; revokes credentials; manages provisional scoring configuration; inspects audit logs; triggers retention purges. |

### 2.1 High-Level Permission Matrix

| Capability | Guest | Candidate | Peer Educator (per skill) | Recruiter (approved) | Mentor | Admin |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Browse landing & public credential check | Yes | Yes | Yes | Yes | Yes | Yes |
| Register / verify email / login / reset password | Yes | — | — | — | — | — |
| Submit identity evidence | No | Own | Own | Own (optional `[OPEN]`) | No | No |
| Create projects, upload evidence, take assessments | No | Own | Own | No | No | No |
| Browse jobs, run match & gap report, apply | No | Own | Own | No | No | No |
| Teach / accept learning sessions for skill X | No | Only if eligible for X | Yes (skill X) | No | No | No |
| Book learning sessions & use wallet | No | Own | Own | No | No | No |
| Publish/manage jobs & view applicants | No | No | No | Own jobs only | No | Read-only audit `[OPEN]` |
| Review evidence & finalize evaluation | No | No | No | No | Assigned only | No (dispute/revoke only) |
| Review identity, approve recruiter, resolve dispute, revoke credential | No | No | No | No | No | Yes |
| View raw identity documents | No | Own (until deleted) | Own (until deleted) | No | No | Assigned/active review only |

---

## 3. Core Acceptance Journey

The end-to-end journey that defines pilot completion:

```mermaid
flowchart LR
    A["Register & Verify Email"] --> B["Submit Identity Evidence"]
    A --> C["Create Project & Upload Evidence"]
    C --> D["Take Practical Assessment"]
    D --> E["Mentor Review & Project Defence"]
    E --> F["Evaluation Finalized & Passport Updated"]
    F --> G["Credential Issued (Public Check)"]
    F --> H["Compare With Target Job (Match & Gap)"]
    H -->|"Gap Found"| I["Find Peer Educator (SkillBarter)"]
    I --> J["Book Session (Reserve Credits or Direct Exchange)"]
    J --> K["Both Confirm Completion (Atomic Settlement)"]
    K --> L["Reassess Skill (New Attempt & Evaluation)"]
    L --> M["Passport Updated (History Preserved)"]
    M --> N["Apply to Job (Choose Shared Evidence)"]
    H -->|"Meets or Wants to Apply Anyway"| N
```

**Non-negotiable journey rule:** A candidate **may apply even with gaps or unverified skills**. Job matching is strictly advisory and **never auto-rejects** candidates.

---

## 4. Functional Requirements

### 4.1 Accounts & Identity (`FR-ACC`, `FR-IDN`)

- **FR-ACC-01:** Email + password registration with 18+ age attestation `[DEFAULT]`.
- **FR-ACC-02:** Email verification, login, logout, and password reset via time-limited single-use tokens. In development, emails print to the backend console (no paid email provider).
- **FR-ACC-03:** Argon2id password hashing, HttpOnly secure cookie sessions (server-side revocable), CSRF protection, and rate limiting on auth endpoints.
- **FR-ACC-04:** Recruiter accounts register in `pending_recruiter_approval` state and cannot publish jobs or view applications until approved by an Administrator.
- **FR-ACC-05:** **Three separate verification statuses** — never merged into one `verified` flag:
  1. `email_verified` (Account Ownership)
  2. `identity_review_status` (`not_submitted` / `pending` / `approved` / `rejected` — Identity Review)
  3. `candidate_skill.verification_status` (`unverified` / `verified` — Skill Verification, per skill)
- **FR-IDN-01:** Candidates submit identity evidence via college email OR manual institutional document upload (private storage, never shown on public profiles or to recruiters).
- **FR-IDN-02:** Administrators review identity submissions manually, record a decision (`approved` / `rejected`) and reason, and log the action to the audit trail.
- **FR-IDN-03:** Identity documents are scheduled for deletion **90 days after the review decision** `[DEFAULT]`, retaining the decision record and audit trail metadata.

### 4.2 Projects & Evidence — ProofChain (`FR-PRJ`, `FR-CRD`)

- **FR-PRJ-01:** Candidates create a project (title, description, repository/demo URL optional, associated skill(s), explicit **individual contribution statement**).
- **FR-PRJ-02:** Candidates upload evidence files: max **20 MB per file**, allow-listed file types `[DEFAULT]` (proposed: PDF, PNG, JPEG, WebP, TXT, MD, CSV, JSON, ZIP; magic-byte validated).
- **FR-PRJ-03:** Each upload records an immutable `EvidenceVersion` with sequential `version_number` and server-computed `sha256_hash`. Existing versions cannot be edited or deleted.
- **FR-PRJ-04:** The UI explicitly displays: *"SHA-256 hash detects file changes after upload and does not prove authorship."*
- **FR-PRJ-05:** Workflow state machine: `draft` -> `submitted` -> (hash & version recorded) -> `under_review` (mentor review + project defence) -> `approved`, `revision_requested`, or `rejected`. If `revision_requested`, the candidate uploads a new immutable version and resubmits.
- **FR-PRJ-06:** Approval finalizes the evaluation, updates the Digital Skill Passport, and issues a signed Credential (exact trigger when coverage < 55% flagged in `[OPEN-02]`).
- **FR-PRJ-07:** Integrity verification endpoint recomputes SHA-256 of stored bytes against the stored `sha256_hash` and reports match/mismatch without exposing raw paths.
- **FR-CRD-01:** Credentials are cryptographically signed (proposed: Ed25519), assigned a unique unguessable `public_token`, and have status `active` or `revoked`.
- **FR-CRD-02:** Public verification route (`/credentials/[token]`) requires no login and reveals **no private data** (no email, no identity documents, no raw uploaded files, no internal mentor feedback).
- **FR-CRD-03:** Administrators can revoke a credential with a mandatory reason; revocation immediately updates the public verification page and writes an audit log entry.

### 4.3 Assessments, Evaluations & Scoring (`FR-ASM`)

- **FR-ASM-01:** Provisional scoring weights stored in versioned configuration (`scoring_config_versions`); every `Evaluation` saves the exact `scoring_config_version_id` used:
  - Practical assessment: **30%**
  - Project quality: **25%**
  - Project defence: **20%**
  - Individual contribution: **15%**
  - Mentor evaluation: **10%**
- **FR-ASM-02:** Missing evaluation components are stored and displayed as `unverified` (never `0`).
- **FR-ASM-03:** `[DEFAULT]` Scoring rules:
  - `score` = weighted average of **available** component scores (`sum(w_i * s_i) / sum(w_i)` over present components).
  - `coverage` = share of total weight present (`sum(w_i) / total_weight`, displayed as percentage `0%–100%`).
  - `verification_status` = `verified` **only if** `practical_assessment` is present **AND** at least one other component is present **AND** `coverage >= 55%`. Otherwise `unverified`.
- **FR-ASM-04:** UI **always** renders **score**, **coverage**, and **verification status** as three distinct attributes.
- **FR-ASM-05:** For the pilot `[DEFAULT]`, practical assessments consist of a structured question set plus a written/uploaded task submission graded by a mentor. **Never execute untrusted candidate code on the server.**
- **FR-ASM-06:** Reassessment creates a new assessment attempt and a new immutable `Evaluation` revision; historical evaluations remain visible in the Passport timeline (component carry-forward policy flagged in `[OPEN-01]`).
- **FR-ASM-07:** Optional AI (Ollama local model) may suggest project defence questions and draft mentor feedback. Outputs are strictly advisory, clearly labelled as AI-drafted, and **a mentor must review and finalize every subjective score**. If Ollama is unreachable, manual review continues uninterrupted.

### 4.4 Jobs, Matching & Skill Gaps (`FR-JOB`)

- **FR-JOB-01:** Approved recruiters create/publish jobs listing required skills, each with `required_score` (0–100) and positive `importance_weight`.
- **FR-JOB-02:** `[DEFAULT]` Match formula:
  `match = sum(weight_i * min(effective_score_i / required_score_i, 1)) / sum(weight_i)`
  - Skills with `verification_status != 'verified'` contribute `0` to the numerator and are explicitly labelled **`Unverified`**, never **`Failed`**.
  - Match breakdown shows the exact per-skill calculation (score, required, weight, capped ratio, contribution, status).
- **FR-JOB-03:** Skill gap report columns: **Skill**, **Candidate Score** (distinctly showing coverage & verification status), **Job Requirement**, **Action**.
  - Example mappings:
    - `React`: 85 (verified) vs 75 -> `Meets`
    - `SQL`: 45 (verified) vs 70 -> `Find Educator`
    - `REST APIs`: unverified vs 70 -> `Complete Assessment`
- **FR-JOB-04:** Candidates may apply to a job even with unmet or unverified skills.
- **FR-JOB-05:** **One application per candidate per job** (enforced by database UNIQUE constraint).
- **FR-JOB-06:** When applying, candidates explicitly select which evidence versions / credentials to share. Recruiters can view **only** applicants to their own jobs and **only** the evidence the candidate shared.
- **FR-JOB-07:** Recruiters manually update application status (`submitted`, `under_review`, `shortlisted`, `interview`, `offered`, `rejected`). No automated rejection or ranking-based filtering.

### 4.5 SkillBarter — Peer Learning & Time Credits (`FR-BAR`)

- **FR-BAR-01:** Teaching eligibility for skill `S`: candidate has `verification_status = 'verified'` and `score >= 70` in skill `S` `[DEFAULT]`.
- **FR-BAR-02:** **Direct exchange:** User A teaches User B skill X and User B teaches User A skill Y (both meeting eligibility for the skill they teach). **No credits move.**
- **FR-BAR-03:** **Time-credit sessions:** 1 credit = 1 hour; stored as **integer minutes**. New accounts receive **120 minutes** `[DEFAULT]` via an append-only `signup_grant` ledger entry.
- **FR-BAR-04:** Booking a credit session **reserves** `duration_minutes` from the learner's available balance (atomic DB check preventing negative available balance).
- **FR-BAR-05:** Credit transfer executes **only after BOTH participants confirm completion**.
- **FR-BAR-06:** Cancellation before completion releases the reservation (cancellation cutoffs noted in `[OPEN-06]`).
- **FR-BAR-07:** Either participant may open a dispute on a session; disputes route to an Administrator for resolution (`release_to_learner`, `pay_educator`, or `split` `[OPEN-06]`).
- **FR-BAR-08:** The ledger (`ledger_transactions`) is **append-only**. Settlement is **atomic and idempotent**: no double spend, no duplicate settlement, no negative balance.
- **FR-BAR-09:** **A learning session never changes a competency score.** Only a new assessment or approved project evaluation can change a score.
- **FR-BAR-10:** Circular (three-way or multi-hop) exchanges are **out of scope**.

### 4.6 Administration & Audit (`FR-ADM`, `FR-AUD`)

- **FR-ADM-01:** Admin console provides queues for: identity reviews, pending recruiter approvals, mentor assignment, open SkillBarter disputes, credential revocation, provisional scoring config versions, and audit log viewer.
- **FR-AUD-01:** Immutable `audit_logs` capture every: identity review decision, recruiter approval/suspension, project status decision, evaluation finalization, credential issuance/revocation, scoring config change, credit movement/reservation/release/dispute resolution, and identity doc deletion.

---

## 5. Non-Functional Requirements

- **Security:** OWASP ASVS-aligned controls — server-side RBAC + object-ownership checks on every endpoint, parameterized SQL via SQLAlchemy, strict Pydantic validation, HttpOnly cookie sessions, CSRF protection, Argon2id, auth rate limits, private file storage outside web root, no untrusted code execution.
- **Privacy:** Identity docs private and purged 90 days post-decision `[DEFAULT]`. Public credential pages expose zero private data. AI prompts omit emails and identity documents. Seed data uses synthetic people only.
- **Accessibility:** WCAG 2.1 AA targets — full keyboard navigation, visible focus states, semantic landmarks/tables, form error announcements, color contrast >= 4.5:1 for text, never conveying status by color alone.
- **Responsiveness:** Fully usable at mobile (375px), tablet (768px), and desktop (1280px+); every major workflow implements loading, empty, and error states.
- **Reliability & Recovery:** Documented `pg_dump` + private storage backup and tested restore procedure. Graceful degradation when Ollama is offline.
- **Cost & Dependencies:** Zero paid APIs or SaaS services. Runs locally via Docker Compose `[DEFAULT]`.

---

## 6. Out of Scope

- College/university portal integration (SIS, SSO, automated transcripts).
- Government ID integration or automated KYC/OCR.
- Native mobile apps (iOS/Android).
- Real-money payments, subscriptions, or payouts.
- Blockchain, NFTs, crypto tokens, or distributed ledgers.
- Circular (3+ party) skill exchanges.
- Automated hiring decisions, auto-rejection, or resume auto-scoring black boxes.
- Executing untrusted candidate source code on the server.

---

## 7. Evaluation & Definition of Done

### 7.1 Acceptance Test Areas (Required Before Done)

1. End-to-end acceptance journey (Section 3) with persisted PostgreSQL data.
2. Unauthorized access (RBAC + IDOR across candidates, recruiters, mentors, admins).
3. Evidence integrity change detection (tampered file triggers SHA-256 mismatch).
4. Duplicate job application rejection (DB constraint + HTTP 409).
5. Concurrent credit settlement & double-spend prevention (parallel requests).
6. Credential revocation reflected immediately on public verification page.
7. Automated accessibility audit (Playwright + axe-core checks + keyboard smoke flow).
8. Backup and restore verification (dump -> fresh DB -> verify counts, hashes, ledger balance).

### 7.2 Evaluation Artifacts

1. **Evidence-based matching vs. resume keyword baseline script** (`eval/`): runs on committed **synthetic candidate profiles** scored against **synthetic independently labelled relevance sets** (explicitly documented as synthetic pilot fixtures, never real hiring claims). Reports Precision@k, NDCG / Spearman correlation, and qualitative breakdown comparing SkillProof matching vs. naive keyword overlap.
2. **Before/After Learning Assessment Template** (`eval/templates/before_after_assessment.md` + optional CSV schema): structured template to record pre-session baseline assessment, SkillBarter session details, post-session reassessment, delta in score/coverage/status, and mentor notes.

---

## 8. Success Criteria for Pilot Release

- Clean clone starts with documented commands in VS Code.
- Migrations and synthetic seed script populate realistic demo accounts for all 5 roles.
- Every screen listed in `DESIGN.md` exists, works on mobile & desktop, and displays loading/empty/error states.
- Zero invented metrics; all test results reported verbatim from real execution.

---

## 9. Assumptions

- Single-tenant pilot deployment (one organization operating SkillProof).
- Single language UI (English) for pilot.
- Local console email delivery in dev; real SMTP pluggable via interface later.
- Timezone stored in UTC, rendered in browser local timezone.

---

## 10. Ambiguities, Conflicts & Open Decisions

Please review and approve or override these items before implementation begins:

| ID | Topic | Ambiguity / Conflict | Proposed Default |
| --- | --- | --- | --- |
| **OPEN-01** | Reassessment & component carry-forward | When a candidate reassesses after a peer learning session, taking *only* the practical assessment (30% weight) alone yields < 55% coverage and would drop a previously verified skill back to `unverified`. | Carry forward the latest approved project components (`project_quality`, `project_defence`, `individual_contribution`, `mentor_evaluation`) into the new immutable `Evaluation` revision, linking back to their source project/evaluation, unless the candidate submits a new project too. |
| **OPEN-02** | Credential issuance trigger | §5.2 says "Approval finalizes the evaluation, updates the passport and issues a credential." What if a mentor approves a project whose combined skill evaluation still lacks `practical_assessment` or has coverage < 55%? | Issue a **Skill Credential** only when the skill reaches `verified` (`practical_assessment` + >= 1 other component + coverage >= 55%). Project approval without verified status updates the Passport as `unverified` (partial coverage) and records a project approval badge/log, issuing the signed credential automatically once verified (or mentor completes practical grading). |
| **OPEN-03** | Multi-skill projects | Can one project serve as evidence for multiple skills (e.g., React + SQL + REST APIs) with distinct component scores per skill, or strictly one skill per project? | Allow 1..N tagged skills per project; mentor creates/finalizes an `Evaluation` per `(project, skill)` or `(candidate, skill)` so each skill has independent score, coverage, and verification status. |
| **OPEN-04** | Identity review gating | Since account ownership (`email_verified`), identity review (`identity_review_status`), and skill verification are separate, which actions require approved identity review? | After `email_verified`, candidates may explore, create draft projects, take assessments, and browse jobs. Require `identity_review_status == 'approved'` to: issue public credentials, be listed as a peer educator, and send job applications. (Alternative: allow everything post-email-verify and show identity status badge to recruiters/learners.) |
| **OPEN-05** | Evidence & identity file rules / scale | Exact rubric scale, practical MCQ-vs-task split, and allow-listed file extensions are not fixed in the brief. | Component scale: integers `0–100`. Practical assessment: optional auto-graded MCQs + mentor-graded task; mentor sets final `practical_assessment` `0–100` score (with default suggested blend 40% MCQ / 60% task). Evidence allow-list: `.pdf, .png, .jpg, .jpeg, .webp, .txt, .md, .csv, .json, .zip` (20 MB max). Identity docs: `.pdf, .png, .jpg, .jpeg` (10 MB max). |
| **OPEN-06** | SkillBarter booking & dispute rules | Exact session durations, cancellation policy, unconfirmed timeouts, direct-exchange structure, and split resolution are unspecified. | Duration: integer minutes in `[15, 240]`, default `60`. Direct exchange: single bilateral `LearningSession` linking `(A teaches skill X, B teaches skill Y)` with 0 credit movement. Either party may cancel while `requested` or `accepted` (before `completed`/dispute) to release reservation. If one party confirms and the other doesn't within 7 days, flag for Admin dispute (never auto-transfer). Admin dispute outcomes: `refund_learner`, `pay_educator`, or `split` (integer minutes summing to reserved amount). |
| **OPEN-07** | Educator eligibility & revocation | When a skill drops below 70 or its credential is revoked, what happens to educator eligibility and existing booked sessions? | Stop listing as eligible for *new* requests immediately; already-`accepted` sessions can proceed or be disputed by either party. Sync `peer_educator` role badge dynamically from eligible skill count + user opt-in `is_accepting_learners` toggle. |
| **OPEN-08** | Role registration & multi-role users | Can one user hold multiple roles (e.g., Candidate + Mentor)? How are Recruiters/Mentors/Admins onboarded? | Many-to-many `user_roles`. Public signup allows `candidate` or `recruiter` (`pending_approval`). `mentor` and `admin` are created via seed/admin grant only. Recruiter company scoping is per-recruiter (`job.recruiter_user_id`) for the pilot. |
| **OPEN-09** | Public credential visibility | Which exact fields should appear on `/credentials/[token]` without leaking private data? | Show: credential ID/token status (`active`/`revoked`), candidate **public display name** (configurable alias in profile), skill name, issued date, revoked date + public revocation reason category (if revoked), verification status, coverage %, score (optional toggle defaulting to shown), issuer (`SkillProof`), signature validity (`valid`/`invalid`). Hide: email, real-name verification docs, project files, defence notes, mentor identity/feedback. |
| **OPEN-10** | Cookie & local tooling setup | `Secure` cookies over plain HTTP can behave inconsistently across clients; inspected machine currently lacks `docker`, `psql`, `pnpm`, and `ollama` (`npm.ps1` blocked by ExecutionPolicy). | Default `SESSION_COOKIE_SECURE=true` with Next.js same-origin proxy on `http://localhost:3000` (and explicit dev env override documented for CLI tools). Confirm whether you will install **Docker Desktop** (recommended) or local **PostgreSQL 16**, and whether to leave **Ollama** optional/disabled initially. |
| **OPEN-11** | College email verification rule | Prompt says "college email or an institutional document reviewed manually." | Treat `.edu`, `.ac.in`, `.edu.in`, `.ac.uk` (configurable allow-list) as recognized college email domains submitted into the manual `identity_reviews` queue with `evidence_type = 'college_email'` (verified via one-time token sent to console). Never auto-approve institutional documents. |
| **OPEN-12** | Age 18+ confirmation | Confirm checkbox attestation vs collecting full date of birth. | Collect explicit `age_confirmed_18_plus` checkbox + UTC timestamp (`age_confirmed_at`) to minimize PII (no government ID / DOB storage needed). |
| **OPEN-13** | Gap report action label for partial coverage | When `practical_assessment` is done (e.g., 30% coverage) but project components are missing (`unverified`), what action label fits best? | Distinct action `submit_project_evidence` (alongside `complete_assessment`, `find_educator`, `meets`). |
