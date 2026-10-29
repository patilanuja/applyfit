# ApplyFit

[![CI](https://github.com/patilanuja/applyfit/actions/workflows/ci.yml/badge.svg)](https://github.com/patilanuja/applyfit/actions/workflows/ci.yml)

A job application tracker that scores how well your resume fits a job description, using an LLM and embeddings.

> **Status:** in development. Nothing is deployed yet.

## What it does

- **Fit analysis:** paste a job description and get a 0–100 fit score, matched skills, missing skills and three tailored resume bullets.
- **Application board:** track every application from Saved → Applied → Interview → Offer → Rejected.
- **Follow-ups:** set a follow-up date and see what's due today.
- **Stats:** applications per week, response rate and average fit score.
- **Guest mode:** try it with a seeded demo account, no sign-up needed.

## Stack

Everything runs on free tiers.

| Layer | Choice |
| --- | --- |
| Frontend | Next.js, TypeScript, shadcn/ui on Vercel |
| Backend API | FastAPI (Python 3.12) on Render |
| Database | Postgres with pgvector on Neon |
| Job queue | Redis on Upstash |
| LLM and embeddings | Ollama locally; Gemini or Groq when hosted |
| Auth | GitHub sign-in with Auth.js |
| Observability | OpenTelemetry and Grafana Cloud |
| Infrastructure | Terraform |
| CI/CD | GitHub Actions |

## Architecture

```mermaid
flowchart LR
    browser([Browser])
    subgraph vercel [Vercel]
        web[Next.js app<br/>Auth.js sign-in]
    end
    subgraph render [Render]
        api[FastAPI API]
        worker[Analysis worker<br/>same process]
    end
    neon[(Neon Postgres<br/>pgvector)]
    upstash[(Upstash Redis<br/>queue, rate limits)]
    llm[Gemini<br/>chat and embeddings]
    grafana[Grafana Cloud]

    browser --> web
    web -- "REST, short-lived JWT" --> api
    api --> neon
    api -- RPUSH --> upstash
    upstash -- BLPOP --> worker
    worker --> neon
    worker --> llm
    api -. OTLP .-> grafana
```

The browser only talks to the Next.js app. Its server components and actions call the API with a short-lived token, so every database query, rate limit and model call goes through one service. Analyses run in a worker inside the API process: the API queues a job in Redis, the worker takes it, retrieves the closest resume chunks from pgvector, scores the fit with the model and saves the result, and the web page polls until it's done.

Terraform creates the four hosted services. On every push to `main`, GitHub Actions builds the API image, pushes it to GHCR and deploys it to Render, while Vercel builds the web app; pull requests get a Vercel preview that a Playwright smoke test opens. See [infra/README.md](infra/README.md).

## Layout

```
web/            Next.js frontend, Playwright smoke test in e2e/
api/            FastAPI service, analysis worker, Alembic migrations
infra/          Terraform for Neon, Upstash, Render and Vercel
observability/  Grafana dashboard
.github/        CI, deploy, Terraform, smoke test and guest reset workflows
```

## Quick start

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22 and [pnpm](https://pnpm.io/).

```sh
git clone https://github.com/patilanuja/applyfit.git
cd applyfit
make dev
```

`make dev` creates `.env` from `.env.example` with a random `AUTH_SECRET` if it doesn't exist, starts Postgres, Redis, Ollama, Grafana and the API in Docker, applies database migrations, then runs the web app on your machine. The first run pulls the Ollama models (about 2 GB), so give it a few minutes.

| Service | URL |
| --- | --- |
| Web | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Grafana | http://localhost:3001 |

To sign in with GitHub locally, [create an OAuth app](https://github.com/settings/applications/new) with the callback URL `http://localhost:3000/api/auth/callback/github`. Put its client ID and secret in `.env` as `AUTH_GITHUB_ID` and `AUTH_GITHUB_SECRET`.

`make seed` fills the shared guest account with demo data: a resume, nine applications at every stage, follow-ups and fit results. It replaces whatever the guest account holds, which is what the nightly reset does in production.

Other targets: `make migrate`, `make test`, `make lint` and `make down`. With the app running, `pnpm --dir web e2e` runs the Playwright smoke test.

`make eval` scores the ten hand-labelled resume and job pairs in `api/tests/eval` with the model `LLM_PROVIDER` names, and reports the mean absolute error against the labels. It makes real model calls and takes several minutes on the local model, so CI doesn't run it.

Grafana has an ApplyFit API dashboard, loaded from `observability/dashboard.json`: API p95 latency, error rate, analyses per day and LLM call latency. The API's traces and logs are under Explore, and a log line links to its trace.

To run ruff, mypy and prettier on every commit, install the hooks once with `uvx pre-commit install`.

## Future work

- Cover letter generation
- Multiple resumes
- Importing a job from a URL
