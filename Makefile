.PHONY: dev down migrate seed test lint api-client eval

# Start Postgres, Redis, Ollama and the API in Docker, then the web app on the host.
dev: .env
	docker compose up -d --build
	$(MAKE) migrate
	pnpm --dir web install
	# Next.js only reads .env files in web/, so pass the root .env through the environment.
	set -a && . ./.env && set +a && pnpm --dir web dev

down:
	docker compose down

# Apply database migrations inside the running api container.
migrate:
	docker compose exec api alembic upgrade head

# Fill the shared guest account with demo data, replacing whatever it holds.
seed:
	docker compose exec api python -m app.services.guest_seed

test:
	cd api && uv run pytest
	pnpm --dir web test

lint:
	cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests
	pnpm --dir web lint
	pnpm --dir web typecheck
	pnpm --dir web format:check

# Score the labelled pairs in api/tests/eval with the configured model and report the
# mean absolute error. It makes real model calls, so CI doesn't run it.
eval:
	cd api && uv run python -m tests.eval.run

# Regenerate the web app's typed API client from the API's OpenAPI spec.
api-client:
	cd api && uv run python -m scripts.export_openapi ../web/lib/api/openapi.json
	pnpm --dir web api:generate

# A new .env gets a random AUTH_SECRET, which the web app and the API share.
.env:
	sed "s|^AUTH_SECRET=$$|AUTH_SECRET=$$(openssl rand -base64 32)|" .env.example > .env
