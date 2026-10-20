# Provider credentials. In CI they come from GitHub secrets as TF_VAR_*.

variable "neon_api_key" {
  description = "Neon API key"
  type        = string
  sensitive   = true
}

variable "neon_org_id" {
  description = "Neon organization to create the project in, such as org-cool-name-12345678"
  type        = string
}

variable "upstash_email" {
  description = "Email of the Upstash account"
  type        = string
}

variable "upstash_api_key" {
  description = "Upstash management API key"
  type        = string
  sensitive   = true
}

variable "render_api_key" {
  description = "Render API key"
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "Render workspace ID, such as usr-... or tea-..."
  type        = string
}

variable "vercel_api_token" {
  description = "Vercel API token"
  type        = string
  sensitive   = true
}

variable "github_repo" {
  description = "GitHub repository, as owner/name"
  type        = string
  default     = "patilanuja/applyfit"
}

# App secrets

variable "auth_secret" {
  description = "Shared by the web app and the API to sign API tokens; at least 32 characters"
  type        = string
  sensitive   = true
}

variable "gemini_api_key" {
  description = "Gemini API key for fit analysis and embeddings"
  type        = string
  sensitive   = true
}

variable "otel_exporter_otlp_endpoint" {
  description = "Grafana Cloud OTLP endpoint; empty sends no telemetry"
  type        = string
  default     = ""
}

variable "otel_exporter_otlp_headers" {
  description = "Grafana Cloud OTLP auth header, as Authorization=Basic%20..."
  type        = string
  default     = ""
  sensitive   = true
}
