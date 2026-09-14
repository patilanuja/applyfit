.PHONY: dev down migrate test lint

# Start Postgres, Redis, Ollama and the API in Docker, then the web app on the host.
dev: .env
	docker compose up -d --build
	$(MAKE) migrate
	pnpm --dir web install
	pnpm --dir web dev

down:
	docker compose down

# Apply database migrations inside the running api container.
migrate:
	docker compose exec api alembic upgrade head

test:
	cd api && uv run pytest
	pnpm --dir web test

lint:
	cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests
	pnpm --dir web lint
	pnpm --dir web format:check

.env:
	cp .env.example .env
