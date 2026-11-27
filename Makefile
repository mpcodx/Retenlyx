.PHONY: test-backend test-frontend build-frontend migrate docker-up docker-down

test-backend:
	cd backend && .venv/bin/pytest -v

test-frontend:
	cd frontend && npm run typecheck

build-frontend:
	cd frontend && npm run build

migrate:
	cd backend && .venv/bin/alembic upgrade head

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
