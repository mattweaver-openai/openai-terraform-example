output "resource_group_name" {
  description = "Resource group name containing foundation resources."
  value       = local.effective_resource_group_name
}

output "resource_group_id" {
  description = "Resource group ID containing foundation resources."
  value       = var.create_resource_group ? azurerm_resource_group.this[0].id : data.azurerm_resource_group.this[0].id
}

output "key_vault_id" {
  description = "Azure Key Vault resource ID."
  value       = azurerm_key_vault.this.id
}

output "key_vault_uri" {
  description = "Azure Key Vault URI."
  value       = azurerm_key_vault.this.vault_uri
}

output "openai_admin_key_secret_uri" {
  description = "Azure Key Vault secret URI for OPENAI_ADMIN_KEY (secret must be populated out-of-band)."
  value       = "${trim(azurerm_key_vault.this.vault_uri, "/")}/secrets/${var.openai_admin_secret_name}"
}

output "ci_user_assigned_identity" {
  description = "User-assigned identity details for CI workload federation."
  value = {
    id           = azurerm_user_assigned_identity.ci.id
    client_id    = azurerm_user_assigned_identity.ci.client_id
    principal_id = azurerm_user_assigned_identity.ci.principal_id
    name         = azurerm_user_assigned_identity.ci.name
  }
}

output "github_federated_credential_id" {
  description = "GitHub federated identity credential ID, if enabled."
  value       = try(azurerm_federated_identity_credential.github[0].id, null)
}

output "azure_devops_federated_credential_id" {
  description = "Azure DevOps federated identity credential ID, if enabled."
  value       = try(azurerm_federated_identity_credential.azure_devops[0].id, null)
}

output "azure_openai_account_id" {
  description = "Azure OpenAI account ID when deployed."
  value       = local.azure_openai_account_id
}

output "azure_openai_endpoint" {
  description = "Azure OpenAI account endpoint when deployed."
  value       = try(data.azurerm_cognitive_account.azure_openai[0].endpoint, null)
}

output "azure_openai_deployment_id" {
  description = "Azure OpenAI deployment resource ID."
  value = var.use_azapi_fallback ? (
    try(azapi_resource.azure_openai_deployment_preview[0].id, null)
    ) : (
    try(azurerm_cognitive_deployment.azure_openai[0].id, null)
  )
}
