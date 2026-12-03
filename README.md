# InterviewIQ — AI Interview Prep Platform

Full-stack AI interview preparation platform built with FastAPI, SQLAlchemy 2, PostgreSQL 16, React 18, TypeScript, Tailwind CSS, and Google Gemini.

## Quick Start (Docker Compose)
```bash
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend API & OpenAPI docs: http://localhost:8000/docs

## Local Development

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # or source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python -m app.cli seed-questions
python -m app.cli create-admin --email admin@interviewiq.local --password AdminPass123
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Testing & Quality Checks
```bash
# Backend
cd backend
pytest --cov=app/modules --cov=app/domain
ruff check app tests
mypy app

# Frontend
cd frontend
npm run lint
npm run build
```
