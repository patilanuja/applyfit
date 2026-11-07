# The API on Render's free plan, run from the image the deploy workflow pushes to
# GHCR. Free instances sleep after 15 idle minutes and take about a minute to wake.
resource "render_web_service" "api" {
  name   = "applyfit-api"
  plan   = "free"
  region = "virginia"

  runtime_source = {
    image = {
      image_url = "ghcr.io/${var.github_repo}-api"
      tag       = "latest"
    }
  }

  health_check_path = "/health"

  env_vars = {
    for name, value in local.api_env : name => { value = value }
    if !contains(local.api_env_unset, name)
  }

  lifecycle {
    # The Render provider can't update a free-plan service: every update sends a
    # maintenance mode setting the API refuses for free plans (render-oss/
    # terraform-provider-render#80). The settings above are applied when the
    # service is created; later changes go through the Render dashboard. The
    # image tag belongs to the deploy workflow, which deploys each commit's SHA.
    ignore_changes = [env_vars, runtime_source]
  }
}

locals {
  api_env = {
    ENVIRONMENT    = "prod"
    DATABASE_URL   = local.database_url
    REDIS_URL      = local.redis_url
    AUTH_SECRET    = var.auth_secret
    ADMIN_TOKEN    = var.admin_token
    CORS_ORIGINS   = local.web_url
    LLM_PROVIDER   = "gemini"
    GEMINI_API_KEY = var.gemini_api_key
    # Keep a fifth of traces, to stay under Grafana Cloud's free caps.
    OTEL_TRACES_SAMPLE_RATE     = "0.2"
    OTEL_EXPORTER_OTLP_ENDPOINT = var.otel_exporter_otlp_endpoint
    OTEL_EXPORTER_OTLP_HEADERS  = var.otel_exporter_otlp_headers
  }
  # Optional settings left out: without an endpoint the API exports no telemetry.
  api_env_unset = var.otel_exporter_otlp_endpoint == "" ? [
    "OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_HEADERS",
  ] : []
}
