output "database_url" {
  description = "API connection string for the Neon database"
  value       = local.database_url
  sensitive   = true
}

output "redis_url" {
  description = "API connection string for the Upstash Redis database"
  value       = local.redis_url
  sensitive   = true
}

output "api_url" {
  description = "Public URL of the API"
  value       = render_web_service.api.url
}

output "web_url" {
  description = "Public URL of the web app"
  value       = local.web_url
}
