# The web app. Vercel's GitHub integration builds web/ on every push: pull
# requests get preview URLs, and main goes to production.
resource "vercel_project" "web" {
  name           = var.vercel_project_name
  framework      = "nextjs"
  root_directory = "web"
  node_version   = "22.x"

  git_repository = {
    type              = "github"
    repo              = var.github_repo
    production_branch = "main"
  }

  # Previews are public, so reviewers can open them without a Vercel login.
  vercel_authentication = {
    deployment_type = "none"
  }
}

locals {
  # Vercel gives a project <name>.vercel.app when that name is free.
  web_url = "https://${vercel_project.web.name}.vercel.app"
}

resource "vercel_project_environment_variables" "web" {
  project_id = vercel_project.web.id
  variables = [
    {
      key       = "NEXT_PUBLIC_API_URL"
      value     = render_web_service.api.url
      target    = ["production", "preview"]
      sensitive = false
    },
    {
      key       = "AUTH_SECRET"
      value     = var.auth_secret
      target    = ["production", "preview"]
      sensitive = true
    },
    {
      key       = "AUTH_GITHUB_ID"
      value     = var.auth_github_id
      target    = ["production", "preview"]
      sensitive = false
    },
    {
      key       = "AUTH_GITHUB_SECRET"
      value     = var.auth_github_secret
      target    = ["production", "preview"]
      sensitive = true
    },
    {
      # Installs the pnpm version package.json names.
      key       = "ENABLE_EXPERIMENTAL_COREPACK"
      value     = "1"
      target    = ["production", "preview"]
      sensitive = false
    },
  ]
}
