output "foundation" {
  value = {
    resource_group_name         = module.azure_foundation.resource_group_name
    key_vault_id                = module.azure_foundation.key_vault_id
    key_vault_uri               = module.azure_foundation.key_vault_uri
    openai_admin_key_secret_uri = module.azure_foundation.openai_admin_key_secret_uri
    ci_user_assigned_identity   = module.azure_foundation.ci_user_assigned_identity
    azure_openai_account_id     = module.azure_foundation.azure_openai_account_id
    azure_openai_deployment_id  = module.azure_foundation.azure_openai_deployment_id
  }
}

output "reconcile" {
  value = {
    project_ids_by_key         = module.openai_admin_reconcile.project_ids_by_key
    service_account_ids_by_key = module.openai_admin_reconcile.service_account_ids_by_key
    key_vault_secret_names     = module.openai_admin_reconcile.key_vault_secret_names
    report_path                = module.openai_admin_reconcile.last_reconcile_report_path
    summary                    = module.openai_admin_reconcile.last_summary
  }
}
