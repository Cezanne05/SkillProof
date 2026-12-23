# SkillProof — UI & UX Design Specification

**Status:** Approved (2026-12-23)  
**Style Direction:** Light canvas, restrained indigo actions, high-trust evidence clarity, role-specific navigation.

---

## 1. Design Principles

1. **Evidence over claims:** Every skill readout separates **score**, **coverage**, and **verification status** into three distinct elements. Never merge them into a single badge like `"85% Verified"`.
2. **Honest integrity cues:** Wherever SHA-256 hashes appear, show the plain-language disclaimer: *"Hash detects file changes after upload; it does not prove authorship."*
3. **Advisory, never automated hiring:** Job matching displays formulas, weights, and `Unverified` labels (never `Failed`). No "auto-reject", "best candidate", or red danger styling for candidates with gaps.
4. **Separate the three account statuses:** Account ownership (`Email Verified`), identity review (`Identity Approved / Pending / Not Submitted / Rejected`), and skill verification (`Verified / Unverified` per skill) always render separately with distinct icons and labels.
5. **Accessible by default:** WCAG 2.1 AA contrast, visible keyboard focus, semantic headings/tables, status conveyed via icon + text (never color alone), mobile-first responsive layouts.
6. **Zero clutter:** Calm whitespace, restrained indigo only for primary actions and active navigation, soft neutral surfaces.

---

## 2. Design Tokens

### 2.1 Color Palette (Light Canvas)

| Token | Hex | Usage |
| --- | --- | --- |
| `--bg-canvas` | `#F8FAFC` | App background canvas (slate-50) |
| `--bg-surface` | `#FFFFFF` | Cards, tables, modals, topbar, sidebar |
| `--bg-subtle` | `#F1F5F9` | Table headers, secondary panels, code/hash chips |
| `--border-default` | `#E2E8F0` | Card and table dividers |
| `--border-strong` | `#CBD5E1` | Input borders, focusable outlines |
| `--text-primary` | `#0F172A` | Headings, body primary (contrast > 15:1 on white) |
| `--text-secondary` | `#475569` | Descriptions, labels, secondary metadata |
| `--text-muted` | `#64748B` | Captions, hints (verify >= 4.5:1 on `#FFFFFF`) |
| `--accent-primary` | `#4F46E5` | Primary buttons, active nav indicator, links (indigo-600) |
| `--accent-hover` | `#4338CA` | Hover state for primary actions (indigo-700) |
| `--accent-soft` | `#EEF2FF` | Active nav background, subtle callout fill (indigo-50) |
| `--status-verified-bg` / `-fg` | `#ECFDF5` / `#065F46` | Verified skill, active credential, approved review |
| `--status-unverified-bg` / `-fg` | `#F1F5F9` / `#334155` | Unverified skill (neutral slate — NOT red) |
| `--status-warning-bg` / `-fg` | `#FFFBEB` / `#92400E` | Pending review, revision requested, low coverage warning |
| `--status-danger-bg` / `-fg` | `#FEF2F2` / `#991B1B` | Rejected, revoked credential, error, integrity mismatch |
| `--status-ai-bg` / `-fg` | `#F5F3FF` / `#5B21B6` | Optional AI-drafted advisory badge (always labelled "AI Draft — Mentor Finalizes") |

### 2.2 Typography

- **UI Sans:** `Inter`, system-ui, `-apple-system`, `Segoe UI`, `Roboto`, sans-serif (loaded via `next/font/google` only if offline-safe fallback works, or bundled/system stack so dev works without external CDNs — prefer system font fallback cleanly).
- **Monospace:** `ui-monospace`, `SFMono-Regular`, `Menlo`, `Consolas`, monospace — used for SHA-256 hashes, credential tokens, version numbers (`v1`, `v2`), config versions, and ledger transaction IDs.
- **Numeric rule:** Apply `tabular-nums` to all scores, coverage percentages, weights, durations, and credit balances.

### 2.3 Spacing, Radius & Elevation

- Spacing scale: Tailwind 4px base (`p-4`, `p-6`, `gap-4`, `gap-6`). Max content width `1280px` (`max-w-7xl`).
- Corner radius: `rounded-lg` (8px) for cards/inputs/buttons, `rounded-full` for status pills, `rounded-xl` (12px) for modals.
- Elevation: flat borders (`border border-slate-200`) over heavy drop shadows; `shadow-sm` only for dropdowns/modals/sticky headers.

---

## 3. Core Reusable Components

### 3.1 Three-Part Competency Readout (Mandatory Pattern)

Everywhere a candidate skill appears (Dashboard, Passport, Gap Report, Educator Search, Mentor Queue, Public Credential):

| Field | Format | Example (Verified) | Example (Partial) | Example (Missing) |
| --- | --- | --- | --- | --- |
| **Score** | `0–100` integer + label (`Provisional` if unverified) or `—` | `85 / 100` | `90 / 100 (provisional)` | `— (No components)` |
| **Coverage** | Thin horizontal bar + exact `%` | `85% coverage` | `30% coverage` | `0% coverage` |
| **Verification** | Distinct pill with icon + text | `[Check] Verified` | `[Clock] Unverified` | `[Minus] Unverified` |

*Tooltip / expandable info:* Shows component breakdown (`Practical 30%`, `Project quality 25%`, `Defence 20%`, `Contribution 15%`, `Mentor eval 10%`), highlighting missing items explicitly as `Unverified` (never `0`), plus `scoring_config_version`.

### 3.2 Three-Status Account Strip (Header / Profile / Dashboard)

Compact strip inside Candidate Dashboard, Passport, and Profile separating:
1. `Email Ownership`: `Verified` / `Pending`
2. `Identity Review`: `Not submitted` / `Pending` / `Approved` / `Rejected`
3. `Verified Skills`: `X of Y skills verified` (links to Passport)

### 3.3 Evidence Version Card & Hash Disclaimer

- Lists immutable versions newest-first (`v3`, `v2`, `v1`), filename, size, MIME type, uploader timestamp, truncated SHA-256 with "Copy full hash" button, "Verify integrity" trigger (recomputes server hash), and authorized "Download" action.
- Persistent subtle info banner above version list: *"SHA-256 hash detects file changes after upload and does not prove authorship."*

### 3.4 Standard Async States (Required on Every Workflow)

- **Loading:** Structural skeletons matching layout dimensions (`aria-busy="true"`), disabled submit buttons with inline spinner during mutations.
- **Empty:** Calm icon, 1-line explanation, single clear CTA (e.g., "No projects yet — Create your first project").
- **Error:** Inline alert (`role="alert"`) with human-readable message, optional `request_id` in muted mono text, and retry action where safe. Never swallow errors silently.

### 3.5 AI Advisory Panel (Mentor Queue Only)

- Distinct soft-violet card titled `"AI Advisory Draft (Optional)"`.
- Shows `"Suggest Defence Questions"` / `"Draft Feedback"` buttons.
- When Ollama is unavailable: calm neutral message (`"Local AI assistant is offline. Continue manual review below."`) with zero blocking error modal.
- Every AI suggestion has an explicit `"Copy into draft notes"` button — never auto-saves or auto-scores.

---

## 4. Navigation Architecture (Role-Specific)

Responsive shell: fixed left sidebar (`w-60`) on desktop (`>= 1024px`), collapsible drawer with hamburger trigger on mobile/tablet (`< 1024px`). Top bar displays page title, optional role switcher (if user holds multiple roles), and account menu (`Sign out`).

- **Public / Guest:** Top navbar only — `How it works`, `Check Credential`, `Sign in`, `Create Account` (primary indigo).
- **Candidate (incl. Peer Educator):**
  - `Dashboard`
  - `Skill Passport`
  - `Projects & Evidence`
  - `Assessments`
  - `Jobs & Gap Reports`
  - `Applications`
  - `Find Educators` (SkillBarter)
  - `Sessions`
  - `Wallet & Ledger`
  - `Identity & Profile` (shows Educator eligibility badge when >= 1 skill >= 70 verified)
- **Recruiter (approved):**
  - `Recruiter Dashboard`
  - `My Jobs`
  - `Applicants`
  - `Profile`
  *(If `pending_approval`: single calm waiting-state banner + read-only profile; job creation disabled.)*
- **Mentor:**
  - `Review Queue`
  - `Assigned Projects`
  - `Practical Gradings`
  - `Completed Reviews`
- **Administrator:**
  - `Overview`
  - `Identity Reviews`
  - `Recruiter Approvals`
  - `Mentor Assignments`
  - `Disputes`
  - `Credentials`
  - `Scoring Config`
  - `Audit Log`

---

## 5. Screen Specifications (All 15 Required Screens)

| # | Screen | Route | Primary Purpose & Key Elements |
| --- | --- | --- | --- |
| 1 | **Landing** | `/` | Calm hero explaining ProofChain + SkillProof Core + SkillBarter + Digital Skill Passport; 3-step visual journey; disclaimer ("No blockchain, no auto-rejection"); CTA to register & link to public credential check. |
| 2 | **Auth** | `/auth/login`, `/auth/register`, `/auth/verify-email`, `/auth/forgot-password`, `/auth/reset-password` | Email/password forms, role selection (`Candidate` or `Recruiter`), 18+ checkbox attestation, inline field errors, rate-limit countdown message, dev note pointing to console for verification emails. |
| 3 | **Candidate Dashboard** | `/dashboard` | Three-status account strip; next recommended action card (journey tracker); summary cards (Verified Skills, Active Projects, Open Sessions, Available Credits in minutes/hours); recent Passport activity. |
| 4 | **Digital Skill Passport** | `/passport` | Profile summary (public display alias, identity status — never docs), grid/table of skills using **Three-Part Competency Readout**, expandable component weights & `scoring_config_version`, chronological evaluation & credential history (with public share link copy button), learning session activity section clearly marked `"Does not change score"`. |
| 5 | **Projects & Evidence** | `/projects`, `/projects/new`, `/projects/[id]` | List & create projects; individual contribution editor; skill tagging; drag-and-drop / file-picker upload (20 MB limit, allow-listed types); immutable version list with SHA-256 + disclaimer banner + integrity check button; status timeline (`draft` -> `submitted` -> `under_review` -> `approved` / `revision_requested` / `rejected`); submit/resubmit button. |
| 6 | **Assessments** | `/assessments`, `/assessments/[skillSlug]` | Browse available skills & current readout; start/reassess practical assessment (structured question set + written/file task submission, **explicitly noting no code executes on server**); review attempt status (`submitted` -> `graded`); history of attempts. |
| 7 | **Jobs** | `/jobs`, `/jobs/[id]` | Search/filter open jobs; each card shows advisory match % (if authenticated candidate), verified vs unverified required skill count, and `"View Gap Report"` CTA. Job detail shows required skills (`weight`, `min score`), full match formula breakdown, and `"Apply (even with gaps)"` modal with explicit evidence/credential sharing checkboxes. |
| 8 | **Gap Report** | `/jobs/[id]/gap-report` | Prominent advisory notice (`"Matching is advisory and never auto-rejects."`). Formula explanation card (`sum(weight * min(score/required, 1)) / sum(weight)`). Table columns: **Skill**, **Candidate Score**, **Coverage**, **Verification**, **Job Requirement**, **Weight**, **Match Contribution**, **Action** (`Meets` / `Find Educator` / `Complete Assessment` / `Submit Project Evidence`). Direct action links + `"Apply to this Job"` CTA. |
| 9 | **Educator Search** | `/educators` | Filter by skill (pre-filled from gap report `?skill=sql`) and mode (`Direct Exchange` / `Time Credits` / `All`). Cards show educator public alias, verified teaching skill (**Score >= 70**, Coverage, Verified pill), identity badge, availability toggle, and `"Request Session"` modal (choosing mode, duration in integer minutes, optional reciprocal skill for direct exchange, proposed message). |
| 10 | **Sessions** | `/sessions`, `/sessions/[id]` | Tabs (`Incoming`, `Outgoing`, `Completed`, `Disputed`). Shows mode (`Direct Exchange` or `Credits: 60 min reserved`), bilateral skills if exchange, status stepper (`requested` -> `accepted` -> `awaiting_confirmation` -> `completed` / `cancelled` / `disputed`), separate **Learner Confirmed** and **Educator Confirmed** indicators, actions (`Accept`, `Decline`, `Cancel`, `Confirm Completion`, `Open Dispute`), note reminding sessions never alter scores. |
| 11 | **Wallet & Ledger** | `/wallet` | Three balance cards in integer minutes (plus formatted hours helper): **Total Balance**, **Reserved (Escrow)**, **Available**. Initial 120-minute grant notice. Append-only ledger table (`timestamp`, `type`, `delta_minutes`, `related_session`, `idempotency_ref`, `description`). Pagination + empty/error states. |
| 12 | **Recruiter Dashboard** | `/recruiter`, `/recruiter/jobs/new`, `/recruiter/jobs/[id]/applicants` | Approval gate banner if pending. Create/edit/publish jobs with skill requirements (`required_score`, `weight`). Applicants table scoped strictly to own jobs — shows candidate alias, advisory match breakdown (with `Unverified` badges), **only** shared evidence/credentials viewer (authorized downloads), manual status selector (`submitted` -> `under_review` -> `shortlisted` -> `interview` -> `offered` / `rejected`). |
| 13 | **Mentor Review Queue** | `/mentor`, `/mentor/reviews/[id]` | Filter tabs (`Pending`, `In Progress`, `Revision Requested`, `Completed`). Split view: left pane shows project info, individual contribution, immutable evidence versions (download + verify hash), practical assessment answers/task submission; right pane shows **AI Advisory Draft** panel (Ollama optional), rubric sliders/inputs (`0–100` with `Not evaluated / Unverified` toggle — never defaulting missing to 0!), defence notes, live preview of resulting Score / Coverage / Verification Status, and actions (`Save Draft`, `Request Revision`, `Approve & Finalize`, `Reject`). |
| 14 | **Admin Console** | `/admin` | Sub-tabs: **Identity Reviews** (private doc viewer + approve/reject + 90-day retention status + manual purge trigger), **Recruiter Approvals**, **Mentor Assignments**, **Disputes** (evidence timeline + resolution form `refund_learner` / `pay_educator` / `split`), **Credentials** (search + revoke with reason), **Scoring Config** (create versioned weight sets; never mutate used versions), **Audit Log** (filter by action/actor/date, read-only). |
| 15 | **Public Credential Check** | `/credentials/[token]` | No login required. Clean verification card showing: Status (`Active` in emerald or `Revoked` in red with reason category + timestamp), Signature check (`Ed25519 Signature Valid` / `Invalid`), Candidate display alias, Skill name, Score / Coverage / Verification Status (distinct readouts), Issued date, Issuer (`SkillProof`). Explicit privacy footnote: *"No email, identity documents, raw project files, or mentor notes are displayed publicly."* |

---

## 6. Accessibility & Keyboard Requirements

- Skip-to-content link as first focusable element.
- Semantic HTML landmarks (`<header>`, `<nav>`, `<main>`, `<footer>`), one `<h1>` per page.
- Visible focus ring (`focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600`).
- Every form control linked to `<label>`, helper text (`aria-describedby`), and error message (`aria-invalid`).
- Modals trap focus, close on `Escape`, and return focus to trigger button.
- Tables use `<th scope="col">`, `<caption>` (sr-only if visually headed), and horizontal scroll wrapper on narrow viewports.
- Target zero critical/serious axe-core violations in Playwright accessibility checks across key screens (landing, login, candidate dashboard, passport, gap report, public credential check).

---

## 7. Mobile Responsiveness Rules

- Breakpoints: mobile `< 640px`, tablet `640px–1023px`, desktop `>= 1024px`.
- Minimum interactive touch target `44×44px` on mobile controls.
- Data tables (Gap Report, Ledger, Applicants) convert to scrollable containers or stacked summary cards on `< 640px` without truncating score/coverage/verification labels.
- No horizontal page overflow at `375px` width.
