.PHONY: install dev test lint format migrate run

install:
	pip install -e ".[dev]"

dev: install
	cp -n .env.example .env || true

test:
	pytest

lint:
	ruff check src tests
	mypy src

format:
	ruff check --fix src tests
	black src tests

migrate:
	alembic upgrade head

run:
	uvicorn stt.main:app --reload --port 8001
