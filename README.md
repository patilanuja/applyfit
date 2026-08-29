# ApplyFit

[![CI](https://github.com/patilanuja/applyfit/actions/workflows/ci.yml/badge.svg)](https://github.com/patilanuja/applyfit/actions/workflows/ci.yml)
[![Tests](https://github.com/patilanuja/applyfit/actions/workflows/tests.yml/badge.svg)](https://github.com/patilanuja/applyfit/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/patilanuja/applyfit)](https://github.com/patilanuja/applyfit/releases)
[![License: MIT](https://img.shields.io/github/license/patilanuja/applyfit)](LICENSE)

A job application tracker that scores how well your resume fits a job description, using an LLM and embeddings.

**Live demo: [applyfit-app.vercel.app](https://applyfit-app.vercel.app)**. Click **Try as guest** to explore a demo account without signing up. The API sleeps when idle on its free plan, so the first request can take about a minute.

![A guest opens the board with its follow-ups, checks the resume, analyzes a job's fit and opens the stats](.github/assets/demo.gif)

The demo above ran locally on llama3.2:3b; the live site uses Gemini.

| Link | |
| --- | --- |
| Live app | [applyfit-app.vercel.app](https://applyfit-app.vercel.app) |
| API docs | [applyfit-api.onrender.com/docs](https://applyfit-api.onrender.com/docs) |
| Releases | [GitHub releases](https://github.com/patilanuja/applyfit/releases), one per push to `main` that passes CI and Tests |
| CI and deploys | [GitHub Actions](https://github.com/patilanuja/applyfit/actions) |
| Test reports | [Tests workflow](https://github.com/patilanuja/applyfit/actions/workflows/tests.yml): pytest, Vitest and Playwright results, API coverage |

## What it does

- **Fit analysis:** paste a job description and get a 0–100 fit score, matched skills, missing skills and three tailored resume bullets. The score then shows on the application's card.
- **Job import:** paste a posting's link and the form fills in the company, role and description.
- **Application board:** track every application from Saved → Applied → Interview → Offer → Rejected. A card opens to read; Edit turns it into a form.
- **Follow-ups:** set a follow-up date and see what's due today.
- **Stats:** applications per week, response rate and average fit score.
- **Guest mode:** try it with a seeded demo account, no sign-up needed.

## Stack

Everything runs on free tiers.

| Layer | Choice |
| --- | --- |
| Frontend | [Next.js](https://nextjs.org), TypeScript, [shadcn/ui](https://ui.shadcn.com) on [Vercel](https://vercel.com) |
| Backend API | [FastAPI](https://fastapi.tiangolo.com) (Python 3.12) on [Render](https://render.com) |
| Database | Postgres with [pgvector](https://github.com/pgvector/pgvector) on [Neon](https://neon.com) |
| Job queue | Redis on [Upstash](https://upstash.com) |
| LLM and embeddings | [Ollama](https://ollama.com) locally; [Gemini](https://ai.google.dev) or [Groq](https://groq.com) when hosted |
| Auth | GitHub sign-in with [Auth.js](https://authjs.dev) |
| Observability | [OpenTelemetry](https://opentelemetry.io) and [Grafana Cloud](https://grafana.com/products/cloud/) |
| Infrastructure | [Terraform](https://www.terraform.io) |
| CI/CD | [GitHub Actions](https://github.com/features/actions), images on GHCR |

## Architecture

How the parts connect while the app runs:

```mermaid
flowchart LR
    user([Browser])
    vercel[Vercel<br/>Next.js web app]
    github[GitHub<br/>sign-in]
    render[Render<br/>FastAPI API and worker]
    neon[(Neon<br/>Postgres and pgvector)]
    upstash[(Upstash<br/>Redis)]
    gemini[Gemini<br/>AI model]
    grafana[Grafana Cloud<br/>monitoring]

    user --> vercel
    vercel -- sign-in --> github
    vercel -- API calls --> render
    render -- data and vectors --> neon
    render -- "queue, rate limits" --> upstash
    render -- "embed, score" --> gemini
    render -. OpenTelemetry .-> grafana
```

The browser only talks to the Next.js app. Its server components and actions call the API with a short-lived token, so every database query, rate limit and model call goes through one service. Analyses run in a worker inside the API process: the API queues a job in Redis, the worker takes it, retrieves the closest resume chunks from pgvector, scores the fit with the model and saves the result, and the web page polls until it's done. OpenTelemetry records every request, query, Redis command and model call, and sends them to Grafana Cloud.

Locally, `make dev` swaps in Ollama for Gemini, Grafana's `otel-lgtm` image for Grafana Cloud, and Postgres and Redis containers for Neon and Upstash.

How a change reaches production:

```mermaid
flowchart LR
    push([Push to main])

    subgraph gha [GitHub Actions]
        ci[CI<br/>lint, types, scans]
        tests[Tests<br/>pytest, Vitest, Playwright]
        deploy[Deploy<br/>build the API image]
        tf[Terraform<br/>plan on PR, apply on main]
    end

    ghcr[(GHCR<br/>image tagged by commit)]
    renderapi[Render<br/>API service]
    vercelweb[Vercel<br/>web app]
    cloud[Neon, Upstash,<br/>Render, Vercel settings]

    push --> ci & tests
    ci & tests -- both pass --> deploy
    deploy -- push image --> ghcr
    deploy -- "deploy by commit, check /health" --> renderapi
    ghcr -. pull .-> renderapi
    push -- Git integration --> vercelweb
    push -- "infra/ changed" --> tf
    tf --> cloud
```

Terraform creates the four hosted services. On every push to `main`, once CI and Tests pass, GitHub Actions builds the API image, pushes it to GHCR and deploys it to Render, while Vercel builds the web app. See [infra/README.md](infra/README.md).

## Request flows

What happens, step by step, when you use each feature. Next.js runs on Vercel, the API and its worker on Render, Postgres on Neon and Redis on Upstash. Paths start with `/api/v1`. Every call from Next.js to the API carries the user's token, and the API scopes every query to that user.

### Sign in

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Next.js
    participant G as GitHub
    participant A as API
    participant DB as Postgres

    U->>W: Sign in with GitHub
    W->>G: Redirect
    G-->>W: One-time code
    W->>G: Code for profile
    W->>W: Sign a 15-min HS256 token, save in cookie
    U->>W: Open board
    W->>A: GET /applications + token
    A->>A: Verify signature, issuer, audience, expiry
    A->>DB: Find or create user, read only their rows
    A-->>W: JSON
    W-->>U: Board
    Note over W,A: Guest: POST /auth/guest, the API signs the token.<br/>Under a minute left: Next.js gets a new token.
```

### Upload a resume

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Next.js
    participant A as API
    participant L as Gemini
    participant DB as Postgres

    U->>W: Upload PDF
    W->>A: POST /resumes (multipart)
    A->>A: Max 2 MB, must be a PDF<br/>pypdf extracts text (in a thread)<br/>split into chunks
    A->>L: Embed chunks
    L-->>A: A 768-number vector per chunk
    A->>DB: Lock user row, old resume inactive,<br/>save text + chunks + vectors, commit
    A-->>W: 201
    W-->>U: New resume shown
    Note over A: PDF not stored. Errors: 413 too large, 415 not a PDF,<br/>422 encrypted or scanned, 503 model down.
```

### Analyze fit

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Next.js
    participant A as API
    participant R as Redis
    participant K as Worker
    participant L as Gemini
    participant DB as Postgres

    U->>W: Analyze fit
    W->>A: POST /applications/:id/analyze
    A->>DB: Application, job description, active resume
    A->>A: input_hash = SHA-256(resume id + job description)
    alt Analyzed before
        A->>DB: Copy result, status done
        A-->>W: 200, no model call
    else Already queued or running
        A-->>W: 202, same id
    else New
        A->>R: INCR daily count (429 over 10, guest 3)
        A->>DB: Insert, status queued, commit
        A->>R: RPUSH id
        A-->>W: 202, new id
    end
    W-->>U: Open /analyses/:id

    R-->>K: BLPOP id
    K->>DB: Status running
    K->>L: Extract must-have and nice-to-have skills
    K->>L: Embed each skill
    K->>DB: pgvector: 3 nearest chunks per skill
    K->>L: Score using only those chunks
    K->>K: Pydantic validates, one retry if invalid
    K->>DB: Save done (score, skills, bullets) or failed (reason)

    loop Every 2 s while queued or running
        W->>A: GET /analyses/:id
        A->>DB: Read, only if the user's
        A-->>W: Status, result when done
    end
    W-->>U: Score, matched and missing skills, 3 bullets
```

### Import a job from its link

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Next.js
    participant A as API
    participant R as Redis
    participant J as Job site
    participant L as Gemini

    U->>W: Paste job link
    W->>A: POST /applications/import
    A->>R: INCR daily count (20, guest 10)
    A->>J: GET page, public hosts only, every redirect checked
    J-->>A: HTML
    alt Has schema.org JobPosting
        A->>A: Company, role, description from it
    else Other page
        A->>L: Name company and role from text
        L-->>A: JSON
    end
    A-->>W: Company, role, description (not saved)
    W-->>U: Form filled in
```

### Move a card

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Next.js
    participant A as API
    participant P as Postgres

    U->>W: Drag card to Applied
    W->>A: POST /applications/{id}/status
    A->>P: SELECT change_application_status(user, id, 'applied')
    activate P
    P->>P: Lock the row (FOR UPDATE)
    P->>P: INSERT status event
    P->>P: UPDATE status
    deactivate P
    P-->>A: Application row (NULL if not the user's)
    A-->>W: Application
    W-->>U: Card in Applied
```

The status and its history row are written by one PL/pgSQL function, so they happen together or not at all. A second move of the same card waits for the row lock and records the status the first one wrote.

## Design decisions

- **Free tiers, chosen for their limits.** Render's free plan has no background workers, so the analysis worker is an asyncio task in the API process. Upstash's free plan caps daily commands, so the worker blocks on `BLPOP` for 30 seconds at a time instead of polling. Render sleeps after 15 idle minutes, so error pages say the API may be waking up, and the nightly guest reset wakes it.
- **Retrieval before scoring.** The model first lists the job's must-have and nice-to-have skills. Each one is embedded and matched against the resume's chunks in pgvector, and only those chunks go into the scoring prompt. Every matched skill quotes its evidence, so a score can be checked.
- **Validated model output.** Replies are parsed into Pydantic models. An invalid reply gets one retry that shows the model its error, and then the analysis fails with a message instead of a guess. The job description sits between delimiters, and the prompt says to ignore instructions inside it.
- **Polling, not WebSockets.** An analysis takes up to a minute or two, so the result page refreshes every 2 seconds. That's simpler to run on free hosting than a socket, and fast enough.
- **One API for everything.** The browser never calls the API itself: Next.js calls it from the server with a 15-minute HS256 token it mints from the Auth.js session. The API checks the token and scopes every query to its user, and a test per resource checks that another user's data answers 404.
- **Plain HTTP clients for the models.** Ollama, Gemini and Groq sit behind one small interface written with `httpx`, without an LLM framework. `LLM_PROVIDER` picks one, and model names are settings, because they change often.
- **Job links read without trusting them.** A job site's schema.org `JobPosting` is used as it stands, with no model call. Other pages give their visible text as the description, and the model only names the company and role. The API fetches public hosts only, checking every address and redirect, so a link can't point it at a private network.
- **Cached results and daily limits.** A result is stored under a hash of the resume and job description, so analyzing the same pair again costs no model call. Other analyses count toward 10 a day per user, or 3 for the shared guest; job imports have their own count of 20, or 10.
- **Migrations at start-up.** Render's free plan has no pre-deploy step, so the container runs `alembic upgrade head` before it serves. If a migration fails, the new container never becomes healthy and the old one stays live.
- **A shared guest account.** Visitors try the app without signing up. A protected endpoint re-seeds it every night, with dates relative to that day, so the board, follow-ups and stats always look current.

## Testing

The [Tests workflow](https://github.com/patilanuja/applyfit/actions/workflows/tests.yml) runs every suite on each push and pull request, and shows a results report for each on the run page.

| Suite | Covers |
| --- | --- |
| pytest | The API: routes, the worker and fit pipeline, auth, rate limits and per-user access, against real Postgres and Redis in containers. Coverage goes on the run summary. |
| Vitest | The web app's helpers: form parsing, dates, API tokens and stats. |
| Playwright | The whole app, started in the pipeline with its database, queue and demo data: sign-in and sign-out, the board, reading, adding, editing, moving and deleting applications, a job link that can't be read, fit scores, the resume and stats. The HTML report, with screenshots, video and traces of failures, is attached to each run. |

The read-only Playwright tests also run against the live site every night.

## Layout

```
web/            Next.js frontend, Playwright tests in e2e/
api/            FastAPI service, analysis worker, Alembic migrations
infra/          Terraform for Neon, Upstash, Render and Vercel
observability/  Grafana dashboard
.github/        CI, tests, deploy, release, Terraform and guest reset workflows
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

Other targets: `make migrate`, `make test`, `make lint` and `make down`. With the app running, `pnpm --dir web e2e` runs the Playwright tests.

`make eval` scores the ten hand-labelled resume and job pairs in `api/tests/eval` with the model `LLM_PROVIDER` names, and reports the mean absolute error against the labels. It makes real model calls and takes several minutes on the local model, so CI doesn't run it.

Grafana has an ApplyFit API dashboard, loaded from `observability/dashboard.json`: API p95 latency, error rate, analyses per day and LLM call latency. The API's traces and logs are under Explore, and a log line links to its trace.

In production the API sends the same traces, metrics and logs to Grafana Cloud, set by `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` (see [infra/README.md](infra/README.md)). To get the dashboard there, import `observability/dashboard.json` and pick the stack's Prometheus data source.

![The ApplyFit API dashboard in Grafana: API p95 latency, error rate, analyses per day and LLM call latency](.github/assets/grafana-dashboard.png)

To run ruff, mypy and prettier on every commit, install the hooks once with `uvx pre-commit install`.

## Future work

- Cover letter generation
- Multiple resumes
