terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 3.116.0"
    }
    azapi = {
      source  = "Azure/azapi"
      version = ">= 2.0.0"
    }
  }
}

locals {
  default_resource_group_name = "${var.name_prefix}-${var.environment}-rg"
  resource_group_name         = coalesce(var.resource_group_name, local.default_resource_group_name)

  resource_name_seed = replace(lower("${var.name_prefix}-${var.environment}"), "/[^a-z0-9-]/", "")
  key_vault_name     = substr(replace(lower("${var.name_prefix}${var.environment}kv"), "/[^a-z0-9]/", ""), 0, 24)

  azure_openai_name = coalesce(var.azure_openai_name, substr(replace("${local.resource_name_seed}-aoai", "-", ""), 0, 24))

  effective_resource_group_name = var.create_resource_group ? azurerm_resource_group.this[0].name : data.azurerm_resource_group.this[0].name
  effective_location            = var.create_resource_group ? azurerm_resource_group.this[0].location : data.azurerm_resource_group.this[0].location
}

resource "azurerm_resource_group" "this" {
  count    = var.create_resource_group ? 1 : 0
  name     = local.resource_group_name
  location = var.location
  tags     = var.tags
}

data "azurerm_resource_group" "this" {
  count = var.create_resource_group ? 0 : 1
  name  = local.resource_group_name
}

resource "azurerm_user_assigned_identity" "ci" {
  name                = "${local.resource_name_seed}-ci-mi"
  location            = local.effective_location
  resource_group_name = local.effective_resource_group_name
  tags                = var.tags
}

resource "azurerm_key_vault" "this" {
  name                          = local.key_vault_name
  location                      = local.effective_location
  resource_group_name           = local.effective_resource_group_name
  tenant_id                     = var.tenant_id
  sku_name                      = var.key_vault_sku_name
  rbac_authorization_enabled    = true
  purge_protection_enabled      = true
  soft_delete_retention_days    = 90
  public_network_access_enabled = !var.enable_private_networking
  tags                          = var.tags
}

resource "azurerm_role_assignment" "ci_identity_secrets_officer" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = azurerm_user_assigned_identity.ci.principal_id
}

resource "azurerm_role_assignment" "additional_secret_officer" {
  for_each = toset(var.additional_key_vault_secret_officer_principal_ids)

  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = each.value
}

resource "azurerm_federated_identity_credential" "github" {
  count = var.github_oidc_enabled && var.github_oidc_subject != null ? 1 : 0

  name                = "github-actions"
  resource_group_name = local.effective_resource_group_name
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  parent_id           = azurerm_user_assigned_identity.ci.id
  subject             = var.github_oidc_subject
}

resource "azurerm_federated_identity_credential" "azure_devops" {
  count = var.azure_devops_oidc_enabled && var.azure_devops_oidc_subject != null && var.azure_devops_oidc_issuer != null ? 1 : 0

  name                = "azure-devops"
  resource_group_name = local.effective_resource_group_name
  audience            = ["api://AzureADTokenExchange"]
  issuer              = var.azure_devops_oidc_issuer
  parent_id           = azurerm_user_assigned_identity.ci.id
  subject             = var.azure_devops_oidc_subject
}

resource "azurerm_virtual_network" "foundation" {
  count = var.enable_private_networking ? 1 : 0

  name                = "${local.resource_name_seed}-vnet"
  location            = local.effective_location
  resource_group_name = local.effective_resource_group_name
  address_space       = var.vnet_address_space
  tags                = var.tags
}

resource "azurerm_subnet" "private_endpoints" {
  count = var.enable_private_networking ? 1 : 0

  name                                          = "snet-private-endpoints"
  resource_group_name                           = local.effective_resource_group_name
  virtual_network_name                          = azurerm_virtual_network.foundation[0].name
  address_prefixes                              = var.private_endpoint_subnet_prefixes
  private_endpoint_network_policies             = "Disabled"
  private_link_service_network_policies_enabled = true
}

resource "azurerm_private_dns_zone" "key_vault" {
  count = var.enable_private_networking ? 1 : 0

  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = local.effective_resource_group_name
  tags                = var.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "key_vault" {
  count = var.enable_private_networking ? 1 : 0

  name                  = "${local.resource_name_seed}-kv-link"
  resource_group_name   = local.effective_resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.key_vault[0].name
  virtual_network_id    = azurerm_virtual_network.foundation[0].id
}

resource "azurerm_private_endpoint" "key_vault" {
  count = var.enable_private_networking ? 1 : 0

  name                = "${local.resource_name_seed}-kv-pe"
  location            = local.effective_location
  resource_group_name = local.effective_resource_group_name
  subnet_id           = azurerm_subnet.private_endpoints[0].id
  tags                = var.tags

  private_service_connection {
    name                           = "keyvault"
    private_connection_resource_id = azurerm_key_vault.this.id
    is_manual_connection           = false
    subresource_names              = ["vault"]
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.key_vault[0].id]
  }
}

module "azure_openai_avm" {
  count = var.deploy_azure_openai && var.use_external_avm_module ? 1 : 0

  source  = "Azure/avm-res-cognitiveservices-account/azurerm"
  version = "0.11.0"

  name      = local.azure_openai_name
  parent_id = var.create_resource_group ? azurerm_resource_group.this[0].id : data.azurerm_resource_group.this[0].id
  location  = local.effective_location
  kind      = "OpenAI"
  sku_name  = var.azure_openai_sku_name

  custom_subdomain_name = coalesce(var.azure_openai_custom_subdomain_name, local.azure_openai_name)
  tags                  = var.tags
}

resource "azurerm_cognitive_account" "azure_openai" {
  count = var.deploy_azure_openai && !var.use_external_avm_module ? 1 : 0

  name                          = local.azure_openai_name
  location                      = local.effective_location
  resource_group_name           = local.effective_resource_group_name
  kind                          = "OpenAI"
  sku_name                      = var.azure_openai_sku_name
  custom_subdomain_name         = coalesce(var.azure_openai_custom_subdomain_name, local.azure_openai_name)
  public_network_access_enabled = var.azure_openai_public_network_access_enabled
  tags                          = var.tags
}

data "azurerm_cognitive_account" "azure_openai" {
  count = var.deploy_azure_openai ? 1 : 0

  name                = local.azure_openai_name
  resource_group_name = local.effective_resource_group_name

  depends_on = [
    module.azure_openai_avm,
    azurerm_cognitive_account.azure_openai,
  ]
}

locals {
  azure_openai_account_id = var.deploy_azure_openai ? data.azurerm_cognitive_account.azure_openai[0].id : null
}

resource "azurerm_cognitive_deployment" "azure_openai" {
  count = var.deploy_azure_openai && !var.use_azapi_fallback ? 1 : 0

  name                 = var.azure_openai_deployment_name
  cognitive_account_id = local.azure_openai_account_id

  model {
    format  = "OpenAI"
    name    = var.azure_openai_model_name
    version = var.azure_openai_model_version
  }

  sku {
    name     = var.azure_openai_deployment_sku_name
    capacity = var.azure_openai_deployment_capacity
  }
}

resource "azapi_resource" "azure_openai_deployment_preview" {
  count = var.deploy_azure_openai && var.use_azapi_fallback ? 1 : 0

  type                      = "Microsoft.CognitiveServices/accounts/deployments@2024-10-01-preview"
  name                      = var.azure_openai_deployment_name
  parent_id                 = local.azure_openai_account_id
  schema_validation_enabled = false

  body = jsonencode({
    properties = merge(
      {
        model = {
          format  = "OpenAI"
          name    = var.azure_openai_model_name
          version = var.azure_openai_model_version
        }
        sku = {
          name     = var.azure_openai_deployment_sku_name
          capacity = var.azure_openai_deployment_capacity
        }
      },
      var.azapi_deployment_properties,
    )
  })

  response_export_values = ["*"]
}

resource "azurerm_private_dns_zone" "cognitive" {
  count = var.enable_private_networking && var.deploy_azure_openai ? 1 : 0

  name                = "privatelink.cognitiveservices.azure.com"
  resource_group_name = local.effective_resource_group_name
  tags                = var.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "cognitive" {
  count = var.enable_private_networking && var.deploy_azure_openai ? 1 : 0

  name                  = "${local.resource_name_seed}-cog-link"
  resource_group_name   = local.effective_resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.cognitive[0].name
  virtual_network_id    = azurerm_virtual_network.foundation[0].id
}

resource "azurerm_private_endpoint" "azure_openai" {
  count = var.enable_private_networking && var.deploy_azure_openai ? 1 : 0

  name                = "${local.resource_name_seed}-aoai-pe"
  location            = local.effective_location
  resource_group_name = local.effective_resource_group_name
  subnet_id           = azurerm_subnet.private_endpoints[0].id
  tags                = var.tags

  private_service_connection {
    name                           = "azure-openai"
    private_connection_resource_id = local.azure_openai_account_id
    is_manual_connection           = false
    subresource_names              = ["account"]
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.cognitive[0].id]
  }
}
