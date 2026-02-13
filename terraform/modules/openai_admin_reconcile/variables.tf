variable "desired_state_path" {
  description = "Path to desired-state YAML file."
  type        = string
}

variable "report_output_path" {
  description = "Path for apply report JSON output."
  type        = string
}

variable "plan_output_path" {
  description = "Optional path for plan report JSON output. Defaults to <report_output_path>.plan.json"
  type        = string
  default     = null
}

variable "openai_admin_key_secret_uri" {
  description = "Optional Azure Key Vault secret URI for OPENAI_ADMIN_KEY retrieval."
  type        = string
  default     = null
}

variable "openai_base_url" {
  description = "OpenAI API base URL."
  type        = string
  default     = "https://api.openai.com/v1"
}

variable "allow_archive" {
  description = "Allow project archive operations."
  type        = bool
  default     = false
}

variable "prune" {
  description = "Enable pruning of unmanaged resources."
  type        = bool
  default     = false
}

variable "allow_admin_key_write" {
  description = "Allow admin API key create/delete operations from desired state."
  type        = bool
  default     = false
}

variable "key_vault_id" {
  description = "Azure Key Vault resource ID used for storing one-time service account keys."
  type        = string
  default     = null
}

variable "key_vault_url" {
  description = "Azure Key Vault URL override used for storing one-time service account keys."
  type        = string
  default     = null
}

variable "runner_command" {
  description = "Command or path used to invoke openai-admin-runner."
  type        = string
  default     = "openai-admin-runner"
}

variable "runner_working_dir" {
  description = "Working directory for local-exec and external plan scripts."
  type        = string
  default     = null
}

variable "enable_plan_stage" {
  description = "Run runner plan via data.external during terraform plan/apply."
  type        = bool
  default     = true
}

variable "enable_apply_stage" {
  description = "Run runner apply via terraform_data local-exec during terraform apply."
  type        = bool
  default     = true
}
