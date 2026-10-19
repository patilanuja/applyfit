# Postgres with pgvector. The first migration creates the vector extension.
resource "neon_project" "applyfit" {
  name       = "applyfit"
  org_id     = var.neon_org_id
  region_id  = "aws-us-east-1"
  pg_version = 16
  # The free plan keeps at most 6 hours of restore history.
  history_retention_seconds = 21600

  branch {
    name          = "main"
    database_name = "applyfit"
    role_name     = "applyfit"
  }
}

locals {
  # The direct host, not the pooler: asyncpg's prepared statements need a
  # session-level connection. asyncpg takes ssl=require, not sslmode.
  database_url = format(
    "postgresql+asyncpg://%s:%s@%s/%s?ssl=require",
    neon_project.applyfit.database_user,
    neon_project.applyfit.database_password,
    neon_project.applyfit.database_host,
    neon_project.applyfit.database_name,
  )
}
