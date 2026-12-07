.PHONY: install dev test lint migrate seed
install:
	cd backend && python -m pip install -e '.[test,quality]'
dev:
	cd backend && uvicorn app.main:app --reload --port 8000
test:
	cd backend && pytest --cov=app --cov-report=term-missing
lint:
	cd backend && ruff check app tests
migrate:
	cd backend && alembic upgrade head
