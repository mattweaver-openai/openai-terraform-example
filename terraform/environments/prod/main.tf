locals {
  common_tags = merge(var.tags, {
    stack = "openai-admin-prod"
  })
}

module "azure_foundation" {
  source = "../../modules/azure_foundation"

  environment               = "prod"
  location                  = var.location
  tenant_id                 = var.tenant_id
  name_prefix               = var.name_prefix
  tags                      = local.common_tags
  github_oidc_subject       = var.github_oidc_subject
  azure_devops_oidc_subject = var.azure_devops_oidc_subject
  azure_devops_oidc_issuer  = var.azure_devops_oidc_issuer

  deploy_azure_openai = var.deploy_azure_openai
}

module "openai_admin_reconcile" {
  source = "../../modules/openai_admin_reconcile"

  desired_state_path          = var.desired_state_path
  report_output_path          = var.report_output_path
  openai_admin_key_secret_uri = coalesce(var.openai_admin_key_secret_uri, module.azure_foundation.openai_admin_key_secret_uri)
  openai_base_url             = var.openai_base_url
  allow_archive               = var.allow_archive
  prune                       = var.prune
  allow_admin_key_write       = var.allow_admin_key_write
  key_vault_id                = module.azure_foundation.key_vault_id

  enable_plan_stage  = var.enable_plan_stage
  enable_apply_stage = var.enable_apply_stage
  runner_command     = var.runner_command
  runner_working_dir = var.runner_working_dir
}
