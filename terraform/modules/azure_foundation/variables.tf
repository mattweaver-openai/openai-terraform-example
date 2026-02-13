variable "environment" {
  description = "Environment name (dev/prod/etc)."
  type        = string
}

variable "location" {
  description = "Azure region for foundation resources."
  type        = string
}

variable "name_prefix" {
  description = "Prefix for resource naming."
  type        = string
}

variable "resource_group_name" {
  description = "Optional existing resource group name."
  type        = string
  default     = null
}

variable "create_resource_group" {
  description = "Create a dedicated resource group when true."
  type        = bool
  default     = true
}

variable "tags" {
  description = "Common tags applied to resources."
  type        = map(string)
  default     = {}
}

variable "tenant_id" {
  description = "Azure tenant ID for Key Vault."
  type        = string
}

variable "key_vault_sku_name" {
  description = "Key Vault SKU tier."
  type        = string
  default     = "standard"
}

variable "openai_admin_secret_name" {
  description = "Key Vault secret name used to store OPENAI_ADMIN_KEY."
  type        = string
  default     = "openai-admin-key"
}

variable "github_oidc_enabled" {
  description = "Enable GitHub Actions federated identity credential."
  type        = bool
  default     = true
}

variable "github_oidc_subject" {
  description = "GitHub OIDC subject string (repo:<org>/<repo>:ref:refs/heads/<branch>)."
  type        = string
  default     = null
}

variable "azure_devops_oidc_enabled" {
  description = "Enable Azure DevOps federated identity credential."
  type        = bool
  default     = true
}

variable "azure_devops_oidc_subject" {
  description = "Azure DevOps OIDC subject string from service connection/workload identity federation."
  type        = string
  default     = null
}

variable "azure_devops_oidc_issuer" {
  description = "Azure DevOps OIDC issuer URL from service connection/workload identity federation."
  type        = string
  default     = null
}

variable "additional_key_vault_secret_officer_principal_ids" {
  description = "Additional principal IDs granted Key Vault Secrets Officer role."
  type        = list(string)
  default     = []
}

variable "enable_private_networking" {
  description = "Create baseline private networking resources and Key Vault private endpoint."
  type        = bool
  default     = false
}

variable "vnet_address_space" {
  description = "Address space for baseline VNet."
  type        = list(string)
  default     = ["10.30.0.0/16"]
}

variable "private_endpoint_subnet_prefixes" {
  description = "Subnet prefixes for private endpoints."
  type        = list(string)
  default     = ["10.30.10.0/24"]
}

variable "deploy_azure_openai" {
  description = "Deploy optional Azure OpenAI account and model deployment resources."
  type        = bool
  default     = false
}

variable "use_external_avm_module" {
  description = "Use Azure Verified Module for cognitive account instead of native azurerm resource."
  type        = bool
  default     = false
}

variable "azure_openai_name" {
  description = "Azure OpenAI account name."
  type        = string
  default     = null
}

variable "azure_openai_custom_subdomain_name" {
  description = "Custom subdomain for Azure OpenAI account."
  type        = string
  default     = null
}

variable "azure_openai_sku_name" {
  description = "SKU name for Azure OpenAI account."
  type        = string
  default     = "S0"
}

variable "azure_openai_public_network_access_enabled" {
  description = "Enable public network access for Azure OpenAI account."
  type        = bool
  default     = false
}

variable "azure_openai_deployment_name" {
  description = "Model deployment name inside Azure OpenAI account."
  type        = string
  default     = "gpt-5"
}

variable "azure_openai_model_name" {
  description = "Azure OpenAI model name."
  type        = string
  default     = "gpt-5"
}

variable "azure_openai_model_version" {
  description = "Azure OpenAI model version."
  type        = string
  default     = "latest"
}

variable "azure_openai_deployment_sku_name" {
  description = "SKU name for Azure OpenAI model deployment."
  type        = string
  default     = "Standard"
}

variable "azure_openai_deployment_capacity" {
  description = "Capacity for Azure OpenAI model deployment SKU."
  type        = number
  default     = 10
}

variable "use_azapi_fallback" {
  description = "Use AzAPI deployment resource for preview properties instead of azurerm_cognitive_deployment."
  type        = bool
  default     = false
}

variable "azapi_deployment_properties" {
  description = "Additional preview deployment properties for AzAPI fallback path."
  type        = map(any)
  default     = {}
}
