# State lives in HCP Terraform (free). The organization and workspace come from
# the TF_CLOUD_ORGANIZATION and TF_WORKSPACE environment variables, and the
# token from TF_TOKEN_app_terraform_io. Set the workspace's execution mode to
# Local, so plans run where the provider credentials are: in GitHub Actions.
terraform {
  cloud {}
}
