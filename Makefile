.PHONY: dev down test lint

# Start Postgres, Redis, Ollama and the API in Docker, then the web app on the host.
dev: .env
	docker compose up -d --build
	pnpm --dir web install
	pnpm --dir web dev

down:
	docker compose down

test:
	cd api && uv run pytest

lint:
	cd api && uvx ruff check . && uvx ruff format --check .
	pnpm --dir web lint

.env:
	cp .env.example .env
