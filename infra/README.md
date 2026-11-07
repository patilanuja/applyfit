# Infrastructure

Terraform creates everything ApplyFit runs on, all on free plans:

| File | Creates |
| --- | --- |
| `neon.tf` | Neon project with the `applyfit` database and role (Postgres 16, pgvector) |
| `upstash.tf` | Upstash Redis database for the job queue and rate limits |
| `render.tf` | Render web service for the API, run from the GHCR image |
| `vercel.tf` | Vercel project for `web/`, linked to the GitHub repository |

Connection strings flow from Neon and Upstash into Render's environment, and the API's URL into Vercel's, so none of them is copied by hand.

The Render service is the exception after it's created. The Render provider can't update a service on the free plan ([render-oss/terraform-provider-render#80](https://github.com/render-oss/terraform-provider-render/issues/80)), so Terraform ignores later changes to its environment and image. Change an API setting in the Render dashboard (Environment, then Save and deploy) and in the matching GitHub secret or variable, so a new service gets the same value. The deploy workflow sets the image for each commit.

The `Terraform` workflow runs `fmt`, `validate` and `plan` on pull requests that touch `infra/` and posts the plan as a comment. On `main` it applies.

## One-time setup

1. **HCP Terraform** (state): create an organization and a workspace, and set the workspace's execution mode to **Local**. Create a user or team API token.
2. **Neon**: create an API key. The organization ID is in the organization's settings.
3. **Upstash**: create a management API key under Account → Management API.
4. **Render**: create an API key under Account settings. The workspace ID (`usr-...` or `tea-...`) is in the workspace settings URL.
5. **Vercel**: create an access token, and install the Vercel GitHub app on this repository. The team ID (`team_...`) is in the team settings.
6. **GitHub OAuth app** for production sign-in, with the callback URL `https://applyfit-app.vercel.app/api/auth/callback/github`.
7. **Gemini**: create an API key in Google AI Studio.

Then add these to the repository under Settings → Secrets and variables → Actions:

| Secrets | Variables |
| --- | --- |
| `TF_API_TOKEN` | `TF_CLOUD_ORGANIZATION` |
| `NEON_API_KEY` | `TF_WORKSPACE` |
| `UPSTASH_API_KEY` | `NEON_ORG_ID` |
| `RENDER_API_KEY` | `UPSTASH_EMAIL` |
| `VERCEL_API_TOKEN` | `RENDER_OWNER_ID` |
| `AUTH_SECRET` (`openssl rand -base64 32`) | `VERCEL_TEAM_ID` |
| | `AUTH_GITHUB_ID` |
| `AUTH_GITHUB_SECRET` | `OTEL_EXPORTER_OTLP_ENDPOINT` (optional) |
| `GEMINI_API_KEY` | `API_URL`, the `api_url` output, after the first apply |
| `ADMIN_TOKEN` (`openssl rand -base64 32`) | |
| `OTEL_EXPORTER_OTLP_HEADERS` (optional) | |

To run it from your machine instead, export the same values as `TF_VAR_*` (see `variables.tf`) along with `TF_CLOUD_ORGANIZATION`, `TF_WORKSPACE` and `TF_TOKEN_app_terraform_io`, then run `terraform init` and `terraform plan`.
