variable "location" {
  type        = string
  description = "Azure region for prod foundation resources."
  default     = "westeurope"
}

variable "tenant_id" {
  type        = string
  description = "Azure tenant ID."
}

variable "name_prefix" {
  type        = string
  description = "Prefix for resource naming."
  default     = "openai-admin"
}

variable "tags" {
  type        = map(string)
  description = "Common tags."
  default = {
    environment = "prod"
    managed_by  = "terraform"
    workload    = "openai-admin-api"
  }
}

variable "desired_state_path" {
  type        = string
  description = "Desired-state YAML path."
  default     = "../../../config/openai-admin.desired-state.v1.yaml"
}

variable "report_output_path" {
  type        = string
  description = "Runner report output path."
  default     = "../../../reports/prod/reconcile-report.json"
}

variable "openai_admin_key_secret_uri" {
  type        = string
  description = "Optional override for OPENAI_ADMIN_KEY secret URI."
  default     = null
}

variable "openai_base_url" {
  type        = string
  description = "OpenAI API base URL."
  default     = "https://api.openai.com/v1"
}

variable "allow_archive" {
  type        = bool
  description = "Allow archive operations in prod (keep false until rollout wave 4)."
  default     = false
}

variable "prune" {
  type        = bool
  description = "Allow prune operations in prod (keep false until rollout wave 4)."
  default     = false
}

variable "allow_admin_key_write" {
  type        = bool
  description = "Allow admin API key write operations from desired state."
  default     = false
}

variable "enable_plan_stage" {
  type        = bool
  description = "Enable plan call during terraform plan."
  default     = true
}

variable "enable_apply_stage" {
  type        = bool
  description = "Enable apply call during terraform apply."
  default     = false
}

variable "runner_command" {
  type        = string
  description = "Command/path used to run openai-admin-runner."
  default     = "openai-admin-runner"
}

variable "runner_working_dir" {
  type        = string
  description = "Working directory for runner commands."
  default     = "."
}

variable "github_oidc_subject" {
  type        = string
  description = "GitHub Actions OIDC subject; null disables GitHub federation."
  default     = null
}

variable "azure_devops_oidc_subject" {
  type        = string
  description = "Azure DevOps OIDC subject; null disables ADO federation."
  default     = null
}

variable "azure_devops_oidc_issuer" {
  type        = string
  description = "Azure DevOps OIDC issuer; required when ADO OIDC is enabled."
  default     = null
}

variable "deploy_azure_openai" {
  type        = bool
  description = "Deploy Azure OpenAI account/deployment in prod."
  default     = false
}
