output "database_url" {
  description = "API connection string for the Neon database"
  value       = local.database_url
  sensitive   = true
}
