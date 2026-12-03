# InterviewIQ — Setup, Run, Environment & Testing Guide

## 1. Environment Variables (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` before running locally or via Docker:

```powershell
# Windows (PowerShell)
copy backend\.env.example backend\.env
```
```bash
# macOS / Linux
cp backend/.env.example backend/.env
```

### Variable Reference

| Variable | Default (`.env.example`) | Description |
|---|---|---|
| `APP_ENV` | `development` | `development` or `production`. In `production`, startup fails if `JWT_SECRET` is empty or unchanged from default. |
| `DATABASE_URL` | `postgresql+asyncpg://interviewiq:interviewiq@localhost:5432/interviewiq` | Async DB URL. Use `sqlite+aiosqlite:///./interviewiq.db` for quick local runs without PostgreSQL. |
| `JWT_SECRET` | `dev-only-change-in-production-secret-key-32bytes` | HS256 signing secret (use a strong 32+ char random string in production). |
| `JWT_EXPIRE_MINUTES` | `30` | Access token lifetime in minutes. |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed frontend origins. |
| `REQUIRE_EMAIL_VERIFICATION` | `false` | `true` requires email verification before login; `false` auto-verifies on register. |
| `LLM_PROVIDER` | `fake` | `gemini` for Google Gemini AI, or `fake` for offline/deterministic responses. |
| `LLM_API_KEY` | *(empty)* | Required when `LLM_PROVIDER=gemini`. |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Gemini model name (e.g. `gemini-3.5-flash-lite`). |
| `LLM_TIMEOUT_SECONDS` | `30` | Timeout per LLM request in seconds. |
| `STORAGE_DIR` | `./data/resumes` | Directory for uploaded resume files (PDF/DOCX). |
| `MAX_RESUME_MB` | `5` | Maximum allowed resume upload size in MB. |
| `SESSION_TIMEOUT_MINUTES` | `60` | Inactivity timeout before `IN_PROGRESS` sessions expire. |
| `QUESTIONS_PER_SESSION` | `8` | Number of questions per mock interview session. |
| `EVAL_RETRY_INTERVAL_SECONDS` | `120` | Background retry interval for `PENDING` answer evaluations. |
| `EVAL_MAX_ATTEMPTS` | `5` | Maximum evaluation retry attempts per answer. |
| `LOGIN_MAX_FAILURES` | `5` | Failed login attempts before temporary lockout. |
| `LOGIN_LOCK_MINUTES` | `15` | Lockout duration in minutes. |
| `RATE_LIMIT_AUTH_PER_MIN` | `10` | Per-IP rate limit on `/api/v1/auth/*`. |
| `RATE_LIMIT_AI_PER_HOUR` | `30` | Per-user hourly rate limit on AI-backed endpoints. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | *(empty / `587`)* | Optional SMTP settings; when `SMTP_HOST` is empty, emails log to console. |
| `APP_BASE_URL` | `http://localhost:5173` | Base URL used in verification and password reset links. |

---

## 2. Running with Docker Compose (PostgreSQL 16 + API + Frontend)

From the repository root:

```bash
# Build and start db, api, and frontend
docker compose up --build

# Or run in detached mode
docker compose up --build -d
```

In another terminal, seed the 60-question bank and create your initial admin account:

```bash
docker compose exec api python -m app.cli seed-questions
docker compose exec api python -m app.cli create-admin --email admin@interviewiq.com --password AdminPass123
```

Stop containers:

```bash
docker compose down
```

- **Frontend:** http://localhost:5173
- **Backend API & Swagger Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/api/v1/health

---

## 3. Running Locally (Without Docker)

### Backend Setup & Run (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env
# Edit .env: set DATABASE_URL=sqlite+aiosqlite:///./interviewiq.db (or your Postgres URL) and LLM_PROVIDER/LLM_API_KEY

# Migrate, seed 60 questions, and create admin user
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.cli seed-questions
.\.venv\Scripts\python.exe -m app.cli create-admin --email admin@interviewiq.com --password AdminPass123

# Start FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Backend Setup & Run (macOS / Linux)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python -m app.cli seed-questions
python -m app.cli create-admin --email admin@interviewiq.com --password AdminPass123
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend Setup & Run (New Terminal)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

### Makefile Shortcuts

From the repository root (if `make` is installed):

```bash
make dev           # Start backend with --reload
make migrate       # Run alembic upgrade head
make seed          # Seed 60 questions
make create-admin  # Create default admin account
make test          # Run pytest with coverage
make lint          # Run ruff, mypy, eslint, and frontend build
```

---

## 4. Tests & Quality Checks

### Backend Tests (`23 tests`)

Run from `backend/`:

```powershell
# Full suite with coverage enforcement (>=85% on app/modules + app/domain)
.\.venv\Scripts\python.exe -m pytest --cov=app/modules --cov=app/domain --cov-fail-under=85 -v
```

| Test Suite | Location | What It Verifies |
|---|---|---|
| **Architecture & Size Limits** | `tests/unit/test_architecture.py` | Layer boundaries (routers/services/infra/persistence), SDK isolation (`google.genai` only in `infrastructure/llm`), no cross-module internal imports, max 300 lines/file, max 40 lines/function. |
| **State Machines & Config** | `tests/unit/test_state_machines.py` | Guarded transitions for `SessionStatus`, `ResumeStatus`, `EvaluationStatus`, and production `JWT_SECRET` validation. |
| **LLM Gateway & Evaluation** | `tests/unit/test_llm_and_eval.py` | Malformed JSON (`InvalidAIResponse`), timeouts (`LLMTimeout`), AI call logging, question bank fallback on LLM error, and `PENDING` evaluation retry to `COMPLETED`. |
| **Service & Validator Edge Cases** | `tests/unit/test_extra_coverage.py` | DOCX resume `ANALYZED` flow, MIME/extension/magic-byte/size validation errors, auth/admin/interview error paths. |
| **Port Contracts** | `tests/contract/test_ports_contract.py` | Behavioral contracts for `PasswordHasher`, `TokenService`, `FileStorage`, `EmailSender`, `BotVerifier`, `SpeechToText`, and `FakeLLMClient`. |
| **Health & Readiness** | `tests/integration/test_health.py` | `/api/v1/health`, `/api/v1/ready`, and security headers (`X-Content-Type-Options`, `X-Frame-Options`). |
| **API End-to-End Flows** | `tests/integration/test_api_flows.py` | Register, login, profile guard, invalid resume rejection, question bank + reporting, full interview flow, advisory results, dashboard, RBAC (403), admin stats, and JWT logout revocation. |
| **Auth Lockout, Resume, Speech & Admin** | `tests/integration/test_coverage_paths.py` | Email verification, account lockout, password reset, PDF resume failure/consent/download/delete, `/api/v1/speech/transcribe`, dashboard endpoints, session expiry, admin CRUD/moderation, and account deletion. |

### Static Analysis & Frontend Build

```powershell
# Backend lint & strict typecheck
cd backend
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m mypy app

# Frontend lint, TypeScript check, and production bundle
cd ../frontend
npm run lint
npm run build
```

### CI Pipeline (`.github/workflows/ci.yml`)

On every push/PR to `main`:
- **Backend job** (Python 3.12 + PostgreSQL 16 service): `alembic upgrade head` -> `ruff check` -> `mypy app` -> `pytest --cov=app/modules --cov=app/domain --cov-fail-under=85`
- **Frontend job** (Node 20): `npm ci` -> `npx tsc --noEmit` -> `npm run lint` -> `npm run build`
