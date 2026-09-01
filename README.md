# ApplyFit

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

## Planned layout

```
web/            Next.js frontend
api/            FastAPI service and background worker
infra/          Terraform
observability/  Grafana dashboard
docs/           PRD and architecture decision records
```

## Getting started

Setup instructions will be added once the scaffold lands. The goal is one command to run everything locally: `make dev`.

## Future work

- Cover letter generation
- Multiple resumes
- Importing a job from a URL
