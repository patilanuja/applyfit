terraform {
  required_version = ">= 1.10"

  required_providers {
    neon = {
      source  = "kislerdm/neon"
      version = "0.18.0"
    }
    upstash = {
      source  = "upstash/upstash"
      version = "2.1.0"
    }
    render = {
      source  = "render-oss/render"
      version = "1.9.2"
    }
    vercel = {
      source  = "vercel/vercel"
      version = "5.33.3"
    }
  }
}

provider "neon" {
  api_key = var.neon_api_key
}

provider "upstash" {
  email   = var.upstash_email
  api_key = var.upstash_api_key
}

provider "render" {
  api_key  = var.render_api_key
  owner_id = var.render_owner_id
}

provider "vercel" {
  api_token = var.vercel_api_token
  team      = var.vercel_team_id
}
