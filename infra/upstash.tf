# Redis for the analysis queue and rate limits. Upstash's free plan has a daily
# command cap; the worker's 30 s BLPOP keeps idle use far below it.
resource "upstash_redis_database" "applyfit" {
  database_name  = "applyfit"
  region         = "global"
  primary_region = "us-east-1"
  tls            = true
  # Queued jobs and rate-limit counters must not be evicted.
  eviction = false
}

locals {
  redis_url = format(
    "rediss://default:%s@%s:%d",
    upstash_redis_database.applyfit.password,
    upstash_redis_database.applyfit.endpoint,
    upstash_redis_database.applyfit.port,
  )
}
