# InterviewIQ — Software Engineering Project Overview

> **Concise Exam & Viva Reference Guide** (Functional + Technical Architecture)

---

## 1. Problem Statement & Overview (Non-Technical View)

**InterviewIQ** is an AI-powered interview preparation platform designed to help candidates practice realistic mock interviews and receive structured, actionable feedback.

### What Happens in the Application (User Journey)
1. **Sign Up & Profile Setup:** A candidate registers, logs in, and sets their target role (e.g., *Backend Engineer*), experience level (*Fresher / Junior / Mid / Senior*), skills, and preferred interview types.
2. **Resume Upload & AI Analysis:** The candidate uploads a PDF or DOCX resume. If they grant **AI usage consent**, the system extracts text, identifies skills/projects/experience, and gives advisory feedback on strengths and gaps.
3. **Question Bank Browsing:** Candidates can browse and filter curated questions by track (*Developer, Analyst, Tester*), difficulty (*Easy, Medium, Hard*), and type (*Technical, Behavioral, HR, Resume-based*), or report flawed questions.
4. **Live Mock Interview (Camera + Voice + Text):**
   - **Mandatory Camera:** The candidate must enable their webcam before questions are unlocked, simulating real interview conditions (local preview only; video is not stored).
   - **Voice-First + Text:** The system reads each question aloud (Text-to-Speech). The candidate records their spoken answer (transcribed to text via Gemini) and can edit/submit it.
   - **Dynamic Questioning:** Questions are generated dynamically by AI using the candidate's profile and consented resume—with automatic fallback to the curated question bank if the AI is unavailable.
5. **AI Grading & Recommendations:** Each answer is graded asynchronously on a **0–10 scale** across role-specific criteria (marked **Advisory AI**). The candidate sees per-question scores, rationale, strong topics (`>= 7.0`), weak topics (`<= 5.0`), and improvement recommendations.
6. **Dashboard & Admin Console:** Candidates track score trends and topic breakdowns on their dashboard. Admins manage users, categories, questions, flagged reports, and view system stats and audit logs.

---

## 2. Technology Stack

| Layer | Technologies Used |
|---|---|
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic |
| **Database** | PostgreSQL 16 (production/Docker), SQLite + `aiosqlite` (local dev/tests) |
| **AI & NLP** | Google Gemini (`google-genai` SDK) for resume analysis, question generation, answer evaluation, and audio transcription (`SpeechToText`), plus `FakeLLMClient` for offline testing |
| **Document Parsing** | `pypdf` (PDF), `python-docx` (DOCX) |
| **Security** | JWT (`HS256`, 30 min, `jti` revocation), `bcrypt` password hashing, sliding-window rate limiter |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router v6, TanStack Query, Axios, Recharts, Lucide Icons, Web `MediaRecorder` & `speechSynthesis` |
| **DevOps & CI** | Docker, Docker Compose (`db`, `api`, `frontend` + `pg_data` & `resume_data` volumes), GitHub Actions (`ruff`, `mypy --strict`, `pytest`, `eslint`, `tsc`, `vite build`) |

---

## 3. Software Architecture & Design Principles

InterviewIQ follows a **Modular Monolith** with **Clean / Hexagonal Architecture (Ports & Adapters)**.

### Layered Dependency Rule (Top -> Bottom Only)
```
API Routers (HTTP)  -->  Services (Business Rules)  -->  Domain (Entities, Enums, Ports)
                                                                 ^
Infrastructure Adapters (Gemini, Bcrypt, Disk, SMTP)  -----------+
Persistence (SQLAlchemy Repositories & Unit of Work)  -----------+
```

### SOLID Principles & Patterns Applied
- **Single Responsibility (SRP):**
  - `router.py`: HTTP request/response mapping only.
  - `service.py`: Business rules and state transitions only (no SQL, HTTP, or SDK calls).
  - `repositories/`: Database queries only.
  - `infrastructure/`: One external system per adapter (e.g., Gemini SDK is isolated strictly inside `infrastructure/llm/`).
- **Open/Closed (OCP):** New interview types or evaluation criteria are added via Strategy registries (`interview/strategies/selector.py`, `evaluation/criteria.py`) without modifying core orchestration.
- **Liskov Substitution (LSP):** Contract tests (`tests/contract/test_ports_contract.py`) run against real and fake adapters (`FakeLLMClient`, `FakeSpeechToText`, `ConsoleEmailSender`).
- **Interface Segregation (ISP):** Separate small `Protocol` ports (`QuestionGenerator`, `AnswerEvaluator`, `ResumeAnalyzer`, `SpeechToText`, `FileStorage`, `Clock`) instead of one fat AI interface.
- **Dependency Inversion (DIP):** Services depend on `Protocol` ports; concrete implementations are wired in one composition root (`app/container.py`).
- **Key Patterns:** Ports & Adapters, Repository + Unit of Work (`SqlAlchemyUnitOfWork` commits one transaction per use case), Strategy, Guarded State Machines (`SessionStatus`, `ResumeStatus`, `EvaluationStatus`), and Centralized Error Mapping (`api/errors.py`).

### Automated Architecture Enforcement
`tests/unit/test_architecture.py` uses Python's `ast` module to fail CI if:
- Routers import persistence/infrastructure/SQLAlchemy.
- Services import infrastructure concretes or SQLAlchemy.
- `google.genai` is imported outside `infrastructure/llm/`.
- Any module imports another module's internal files (only `service` or `schemas` allowed).
- Any file exceeds **300 lines** or any function exceeds **40 lines**.

---

## 4. Core Modules & Responsibilities

| Module | Responsibility |
|---|---|
| `auth` | Registration, email verification, login, account lockout (5 failures -> 15 min), logout (`jti` revocation), password reset, RBAC (`CANDIDATE`, `ADMIN`). |
| `profile` | Candidate profile CRUD and cascading hard account deletion. |
| `resume` | File validation (MIME + extension + magic bytes + 5 MB limit), disk storage, background text extraction + AI analysis, consent toggle. |
| `question_bank` | Browsing/filtering curated questions (`DEVELOPER`, `ANALYST`, `TESTER`) and reporting bad questions. |
| `question_generation` | Generates personalized questions via Gemini using profile + consented resume, validates output, and falls back to the bank on failure. |
| `interview` | **Sole orchestrator:** starts sessions, snapshots questions, enforces sequential answers, handles early end (`INCOMPLETE`) and inactivity expiry (`EXPIRED`), triggers evaluation. |
| `evaluation` | Evaluates answers asynchronously with a calibrated 0–10 rubric; failures stay `PENDING` and are retried by a background asyncio loop every 120s (max 5 attempts). |
| `speech` | Transcribes recorded `.webm` voice answers via `SpeechToText` port (`GeminiSpeechToText` or `FakeSpeechToText`). |
| `dashboard` | Read-only aggregation of session history, score trends, topic averages, and recommendations. |
| `admin` & `audit` | User management, question/category CRUD, report resolution, system counts, and transactional audit logging (including justified resume moderation). |

---

## 5. Data Model (15 PostgreSQL Tables)

- **Identity & Auth:** `users`, `one_time_tokens`, `revoked_tokens`, `profiles` (1:1 with user)
- **Resumes:** `resumes` (`UPLOADED -> PROCESSING -> ANALYZED | FAILED`, JSONB `analysis` & `advisory_feedback`)
- **Question Bank:** `categories` (unique `name + role_track`), `questions`, `question_reports`
- **Interviews & Grading:** `interview_sessions` (`IN_PROGRESS -> COMPLETED | INCOMPLETE | EXPIRED`), `session_questions` (immutable snapshot), `answers`, `evaluations` (`PENDING -> COMPLETED`, JSONB `criteria_scores`), `recommendations`
- **Observability & Governance:** `ai_call_logs` (latency/status only, never prompts or answers), `audit_logs` (admin mutations)

---

## 6. Key Non-Functional Requirements (Security, Reliability, Testing)

- **Security:**
  - `bcrypt` password hashing; JWT HS256 with `jti` revocation on logout.
  - Per-IP rate limiting on `/auth/*` (10/min) and per-user limiting on AI endpoints (30/hr).
  - Ownership checks on all candidate resources (non-owner gets `404`); RBAC guard `require_role(ADMIN)` on `/admin/*`.
  - Prompt-injection mitigation: untrusted resume text and candidate answers are delimited (`<RESUME_TEXT>`, `<CANDIDATE_ANSWER>`) with instructions to ignore embedded commands.
  - Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`).
- **Reliability & Fault Tolerance:**
  - `LLMGateway` enforces 30s timeout, up to 2 retries with backoff, and strict Pydantic JSON validation.
  - If AI question generation fails, the session seamlessly uses the seeded question bank.
  - If AI answer grading fails, the answer is never given a fake score—it stays `PENDING` and is retried automatically while the UI polls every 3s.
- **Verification & Testing:**
  - **23 backend tests** (unit, architecture AST checks, port contracts, end-to-end API integration tests) achieving **>94% coverage** on `app/modules` + `app/domain` (CI enforces `>= 85%`).
  - Static checks: `ruff`, `mypy --strict`, `eslint`, and `tsc && vite build`.
