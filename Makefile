.PHONY: dev test lint migrate seed create-admin

dev:
	cd backend && .venv/Scripts/python -m uvicorn app.main:app --reload

test:
	cd backend && .venv/Scripts/python -m pytest --cov=app/modules --cov=app/domain

lint:
	cd backend && .venv/Scripts/python -m ruff check app tests && .venv/Scripts/python -m mypy app
	cd frontend && npm run lint && npm run build

migrate:
	cd backend && .venv/Scripts/python -m alembic upgrade head

seed:
	cd backend && .venv/Scripts/python -m app.cli seed-questions

create-admin:
	cd backend && .venv/Scripts/python -m app.cli create-admin --email admin@interviewiq.local --password ChangeMe123
