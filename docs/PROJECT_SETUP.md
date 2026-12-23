# SkillProof — Project Setup & VS Code Guide

**Status:** Approved (2026-12-23) — Chosen runtime: Docker Desktop + Compose (Option A)  
**Target Directory:** `C:\Users\cezan\.gemini\antigravity\scratch\skillproof`

---

## 1. Observed Local Environment (Inspected 2026-12-23)

Before writing setup steps, the local Windows machine was checked:

| Tool | Status | Version / Path |
| --- | --- | --- |
| OS | Windows | PowerShell 5.1 |
| Git | Installed | `2.56.1.windows.2` (`C:\Program Files\Git\cmd\git.exe`) |
| Python | Installed | `3.12.10` (`py` launcher also available) |
| Node.js | Installed | `v26.15.1` (`C:\Program Files\nodejs\node.exe`) |
| npm | Installed (`npm.ps1` blocked) | PowerShell ExecutionPolicy blocks `npm.ps1`; use **`npm.cmd`** or allow `RemoteSigned` |
| VS Code CLI | Installed | `C:\Users\cezan\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd` |
| WSL | Present | `C:\WINDOWS\system32\wsl.exe` |
| Docker / Compose | **Not found** | Not on PATH and `Docker Desktop.exe` absent |
| PostgreSQL (`psql` / `pg_ctl`) | **Not found** | Not on PATH and `C:\Program Files\PostgreSQL` absent |
| pnpm | **Not found** | Use `npm.cmd` (no extra install needed) |
| Ollama | **Not found** | Optional — manual mentor review works without it |

> **Action needed when approving:** Choose **Option A** (install Docker Desktop with WSL2 backend — matches `[DEFAULT]` Docker Compose stack cleanly) or **Option B** (install PostgreSQL 16 locally on Windows and run backend/frontend natively in VS Code). Do **not** substitute SQLite for PostgreSQL, since triggers, `CHECK` constraints, `SELECT ... FOR UPDATE`, and concurrency tests require PostgreSQL.

---

## 2. Target Repository Layout

```text
skillproof/
├── .env.example                 # Safe configuration template (copy to .env)
├── .gitignore                   # Ignores .env, storage/, keys, venv, node_modules
├── .vscode/
│   ├── extensions.json          # Python, Pylance, Ruff, ESLint, Tailwind, Playwright
│   ├── settings.json            # Format-on-save, Python interpreter path, TS SDK
│   ├── tasks.json               # Start DB / Backend / Frontend / Migrate / Seed / Test
│   └── launch.json              # FastAPI debugpy + Next.js attach/server configs
├── AGENTS.md                    # Agent operating instructions
├── README.md                    # Full setup, demo accounts, demo script
├── docker-compose.yml           # postgres:16, backend, frontend, optional ollama profile
├── docs/                        # Approved specs (PRD, DESIGN, ARCHITECTURE, etc.)
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml           # FastAPI, SQLAlchemy 2, Alembic, psycopg, argon2-cffi, cryptography, httpx, pytest
│   ├── alembic.ini
│   ├── alembic/versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── cli.py               # seed, purge-expired-identity-docs, generate-signing-keys
│   │   ├── core/
│   │   ├── infra/               # storage.py, email.py
│   │   └── modules/             # accounts, identity, proofchain, assessments, passport, credentials, jobs, skillbarter, ai_assist, audit
│   └── tests/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── next.config.ts           # /api/v1 rewrite proxy + security headers
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   └── lib/
│   └── tests/e2e/               # Playwright + axe-core
├── storage/                     # Gitignored PRIVATE file storage (outside web root)
│   ├── evidence/
│   ├── identity_docs/
│   └── assessment_tasks/
├── keys/                        # Gitignored local Ed25519 keypair (dev generated)
├── scripts/                     # backup.ps1/.sh, restore.ps1/.sh
└── eval/                        # Matching vs keyword baseline + before/after template
```

---

## 3. Running in VS Code — Two Supported Paths

First open the project folder in VS Code:
```powershell
code C:\Users\cezan\.gemini\antigravity\scratch\skillproof
```

### Option A — Docker Compose (`[DEFAULT]`, Recommended Once Docker Desktop Is Installed)

1. Install **Docker Desktop for Windows** (WSL2 backend) and start it.
2. Copy `.env.example` to `.env` (generate signing keys or let dev entrypoint warn & generate local keys).
3. From the VS Code integrated terminal:
   ```powershell
   docker compose up --build -d
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.cli generate-signing-keys
   docker compose exec backend python -m app.cli seed
   ```
4. Optional local AI (`Ollama`):
   ```powershell
   docker compose --profile ai up -d ollama
   docker compose exec ollama ollama pull llama3.2:3b
   ```
   Set `OLLAMA_ENABLED=true` in `.env` and restart `backend`.
5. URLs:
   - Frontend: `http://localhost:3000`
   - Backend API docs (dev): `http://localhost:8000/api/v1/docs`
   - Readiness check: `http://localhost:8000/api/v1/ready`

### Option B — Native Local Run in VS Code (Requires Local PostgreSQL 16)

1. Install **PostgreSQL 16** (create database `skillproof` and `skillproof_test`, user matching `.env`).
2. Copy `.env.example` to `.env` and set `DATABASE_URL=postgresql+psycopg://...localhost:5432/skillproof` and `BACKEND_INTERNAL_URL=http://127.0.0.1:8000`.
3. Backend setup (terminal 1):
   ```powershell
   cd backend
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   .\.venv\Scripts\python.exe -m app.cli generate-signing-keys
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m app.cli seed
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```
4. Frontend setup (terminal 2 — using `npm.cmd` due to ExecutionPolicy):
   ```powershell
   cd frontend
   npm.cmd install
   npm.cmd run dev
   ```
5. Or press **`Ctrl+Shift+B`** / **`F5`** in VS Code using the planned `.vscode/tasks.json` and `.vscode/launch.json` once Slice 1 creates them.

---

## 4. Planned `.env.example` Variables

| Group | Variable | Example / Default | Notes |
| --- | --- | --- | --- |
| App | `APP_ENV` | `development` | `development` \| `test` \| `production` |
| App | `FRONTEND_ORIGIN` | `http://localhost:3000` | Used for CSRF `Origin` validation & dev email links |
| App | `BACKEND_INTERNAL_URL` | `http://127.0.0.1:8000` | Next.js rewrite target (`http://backend:8000` inside Compose) |
| DB | `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `skillproof` / `change_me_dev_only` / `skillproof` | Used by Compose & scripts |
| DB | `DATABASE_URL` | `postgresql+psycopg://skillproof:change_me_dev_only@localhost:5432/skillproof` | App DB |
| DB | `TEST_DATABASE_URL` | `postgresql+psycopg://skillproof:change_me_dev_only@localhost:5432/skillproof_test` | Isolated pytest DB |
| Auth | `SESSION_COOKIE_NAME` | `sp_session` | `HttpOnly`, `SameSite=Lax` |
| Auth | `SESSION_COOKIE_SECURE` | `true` | Keep `true` in prod; browsers treat `localhost` as trustworthy |
| Auth | `SESSION_TTL_HOURS` | `24` | Server-side session expiry |
| Auth | `AUTH_RESET_TOKEN_TTL_MIN` | `30` | Single-use password reset token |
| Storage | `PRIVATE_STORAGE_ROOT` | `../storage` (native) or `/data/storage` (Compose) | **Must be outside web root** |
| Storage | `MAX_EVIDENCE_UPLOAD_BYTES` | `20971520` | 20 MB |
| Storage | `MAX_IDENTITY_DOC_BYTES` | `10485760` | 10 MB |
| Identity | `COLLEGE_EMAIL_DOMAINS` | `.edu,.ac.in,.edu.in,.ac.uk` | Recognised domains for manual review queue |
| Identity | `IDENTITY_DOC_RETENTION_DAYS` | `90` | Post-decision purge window |
| Signing | `CREDENTIAL_SIGNING_PRIVATE_KEY_PATH` | `../keys/ed25519_private.pem` | Gitignored; generated by CLI |
| Signing | `CREDENTIAL_SIGNING_PUBLIC_KEY_PATH` | `../keys/ed25519_public.pem` | Public verification key |
| Email | `EMAIL_BACKEND` | `console` | Dev prints emails to console |
| Credits | `NEW_USER_SIGNUP_MINUTES` | `120` | Granted via append-only ledger entry |
| AI | `OLLAMA_ENABLED` | `false` | Optional advisory drafts only |
| AI | `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint |
| AI | `OLLAMA_MODEL` | `llama3.2:3b` | Configurable local model |
| AI | `OLLAMA_TIMEOUT_SECONDS` | `15` | Fail-fast to manual review |

---

## 5. Planned VS Code Extensions & Debug Config

- **Recommended extensions (`.vscode/extensions.json`):**
  - `ms-python.python`, `ms-python.vscode-pylance`, `charliermarsh.ruff`
  - `dbaeumer.vscode-eslint`, `esbenp.prettier-vscode`, `bradlc.vscode-tailwindcss`
  - `ms-playwright.playwright`, `ms-azuretools.vscode-docker`
- **Debug (`launch.json`):**
  - `Backend: FastAPI (Uvicorn)` (debugpy on port 8000)
  - `Backend: Pytest Current File`
  - `Frontend: Next.js Server`

---

## 6. Windows-Specific Notes & Troubleshooting

- **`npm.ps1 cannot be loaded`:** Windows PowerShell defaults to `Restricted`. Use `npm.cmd` (works immediately without changing policy), or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` yourself if desired.
- **Port conflicts (`3000`, `8000`, `5432`):** Check with `Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue`.
- **Line endings:** Keep `.gitattributes` enforcing LF for `.sh`, `.py`, `.ts`, `.tsx`, `.md` so Docker Linux containers never choke on CRLF.
- **Backup & Restore:** Planned `scripts/backup.ps1` and `scripts/restore.ps1` wrap `pg_dump`/`pg_restore` and archive `storage/` with SHA-256 checksum verification.
- **Playwright browsers:** Install once with `npx.cmd playwright install chromium` (and `ms-playwright` binaries).
- **Ollama offline:** Leave `OLLAMA_ENABLED=false`. Mentor review UI gracefully shows `"Local AI assistant is offline"` and full manual grading works.
