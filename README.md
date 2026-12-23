# SkillProof

Evidence-based recruitment and peer learning — **ProofChain** (identity review, immutable evidence versions, and Ed25519-signed credentials — **NOT** blockchain), **SkillProof Core** (practical assessments, provisional weighted scoring, advisory job matching, and skill-gap reports), and **SkillBarter** (direct skill exchange & atomic integer-minute time credits), all feeding a **Digital Skill Passport**.

> **Status:** All 14 vertical slices implemented (Slices 1–14 per [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)).

## Documentation

- [AGENTS.md](AGENTS.md)
- [docs/PRD.md](docs/PRD.md)
- [docs/DESIGN.md](docs/DESIGN.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DATABASE.md](docs/DATABASE.md)
- [docs/API.md](docs/API.md)
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
- [docs/PROJECT_SETUP.md](docs/PROJECT_SETUP.md)

## Quick Start in VS Code (Docker Desktop + Compose)

1. Ensure **Docker Desktop for Windows** is running.
2. Open the project folder in VS Code:
   ```powershell
   code C:\Users\cezan\.gemini\antigravity\scratch\skillproof
   ```
3. Copy `.env.example` to `.env` (if not already present):
   ```powershell
   Copy-Item .env.example .env
   ```
4. Build and start PostgreSQL 16, FastAPI backend, and Next.js frontend:
   ```powershell
   docker compose up --build -d postgres backend frontend
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.cli generate-signing-keys
   docker compose exec backend python -m app.cli seed
   ```
5. Open **`http://localhost:3000`** in your browser.
   *(Always use `http://localhost:3000`, which proxies `/api/v1/*` same-origin to FastAPI inside Docker.)*

Optional local AI (`Ollama`, disabled by default — manual mentor review works without it):
```powershell
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull llama3.2:3b
```
Set `OLLAMA_ENABLED=true` in `.env` and restart `backend`.

## Synthetic Demo Accounts (Dev Only)

Shared password for all seeded synthetic accounts: **`SkillProof123`**

| Role | Email | Seeded State |
| --- | --- | --- |
| **Administrator** | `admin@skillproof.example` | Identity review, recruiter approvals, disputes, credential revocation, scoring config, audit log |
| **Mentor** | `mentor@skillproof.example` | Review queue, rubric scoring, optional AI draft fallback, evaluation finalization |
| **Recruiter (approved)** | `recruiter@skillproof.example` | Owns 2 published jobs (*Junior Full-Stack Engineer*, *Backend API Intern*) |
| **Recruiter (pending)** | `pending.recruiter@skillproof.example` | Blocked until Admin approves |
| **Candidate (Maya P.)** | `maya.patel@skillproof.example` | Email verified, Identity approved, React **85** verified (85% cov), SQL **45** verified (70% cov), REST APIs **unverified**, 120 min wallet |
| **Peer Educator (Arjun N.)** | `arjun.nair@skillproof.example` | Email verified, Identity approved, SQL **82** verified (100% cov — eligible educator), active SQL credential + revoked Docker demo credential, 120 min wallet |
| **Candidate (Lina C.)** | `lina.chen@skillproof.example` | Email verified, Identity **pending**, fresh 120 min wallet |

### Sample Public Credential Check Links (No Login Required)

- Active React credential (Maya P.): `http://localhost:3000/credentials/sp_cred_vwrpjucnvyZZDkXdgUKBNlY-`
- Active SQL credential (Arjun N.): `http://localhost:3000/credentials/sp_cred_OTuFxxGmiZcB6s2hirtectmL`
- Revoked Docker credential (Arjun N.): `http://localhost:3000/credentials/sp_cred_q5NXXpoFY9AAM1YnsIb945cU`

*(Public tokens are generated when running `seed` on a fresh DB; copy your local tokens from `/passport` or `/admin` → Credentials.)*

## End-to-End Live Demo Script

1. **Gap report:** Sign in as `maya.patel@skillproof.example` / `SkillProof123`. Open **Jobs & Gap Reports** → *Junior Full-Stack Engineer* → **View gap report**.
   - React: `85` vs `75` → **Meets**
   - SQL: `45` vs `70` → **Find educator**
   - REST APIs: `Unverified` vs `70` → **Complete assessment** (note: `61.61%` advisory match, never auto-rejects)
2. **ProofChain evidence:** Open **Projects & Evidence** → **New project**, upload `v1` and `v2`, inspect the SHA-256 hash disclaimer (*detects file changes; does not prove authorship*), click **Verify integrity**, and submit for mentor review.
3. **Practical assessment:** Open **Assessments** → **REST APIs** (no code executes on server), submit answers + task explanation.
4. **Mentor review:** Sign in as `mentor@skillproof.example` → **Mentor Review Queue** → open assigned review → test **AI Advisory Draft** (shows offline fallback safely if Ollama is disabled) → score rubric → **Approve & Finalize** (issues Ed25519 credential).
5. **Passport & public credential:** Back as Maya, open **Skill Passport** (`/passport`) and open the credential's **Public check** link (shows zero email, docs, files, or mentor notes).
6. **SkillBarter peer learning:** From the SQL gap, click **Find educator** → request a `60 min` time-credit session with **Arjun N.** (wallet reserves 60 min). Accept & confirm as Arjun, confirm as Maya → wallet settles atomically (`60` / `180` min) and SQL score stays `45` (sessions never change scores).
7. **Reassessment & apply:** Reassess SQL as Maya, approve as Mentor (prior project components carry forward to keep coverage `70%`), watch gap update to **Meets**, then apply to the job selecting only the evidence/credentials you want to share.
8. **Recruiter isolation:** Sign in as `recruiter@skillproof.example` → **Recruiter Dashboard** → **Applicants** → verify only shared evidence appears and manually update application status.
9. **Admin console:** Sign in as `admin@skillproof.example` → **Admin Console** (`/admin`) to approve Lina's identity review, approve `pending.recruiter@skillproof.example`, revoke a credential, inspect scoring config v1 (`30/25/20/15/10`), resolve disputes, and review the append-only audit log.

## Running Tests, Evaluation & Backups

```powershell
# Backend lint & full PostgreSQL integration + concurrency + security suite
docker compose exec backend ruff check --select F,I app tests
docker compose exec backend pytest -v

# Identity document 90-day retention purge dry-run
docker compose exec backend python -m app.cli purge-expired-identity-docs --dry-run

# Frontend typecheck, lint & production build (use npm.cmd in PowerShell)
cd frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build

# Playwright accessibility & mobile-375 overflow tests (stack must be running on :3000)
npx.cmd playwright test

# Matching vs naive resume keyword baseline (SYNTHETIC fixtures only)
cd ..
python eval/compare_matching.py

# Backup & restore verification
.\scripts\backup.ps1
.\scripts\restore.ps1 -BackupDir .\backups\<timestamp>
```

## Notes for Windows / VS Code

- Use `npm.cmd` (not `npm`) in PowerShell if script execution policy blocks `npm.ps1`.
- After adding new Next.js route folders on Windows bind mounts, restart the frontend container (`docker compose restart frontend`).
- Dev email links (email verification, college email confirmation, password reset) print to `docker compose logs -f backend`.
- Never commit `.env`, `keys/`, `storage/`, or real personal data.
