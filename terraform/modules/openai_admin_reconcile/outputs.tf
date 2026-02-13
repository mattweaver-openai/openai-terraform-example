output "project_ids_by_key" {
  description = "Map of desired-state project key to OpenAI project ID."
  value       = try(local.effective_outputs.project_ids_by_key, {})
}

output "service_account_ids_by_key" {
  description = "Map of <project_key>:<service_account_key> to OpenAI service account ID."
  value       = try(local.effective_outputs.service_account_ids_by_key, {})
}

output "key_vault_secret_names" {
  description = "List of Key Vault secret names written by the runner."
  value       = try(local.effective_outputs.key_vault_secret_names, [])
}

output "project_runtime_base_urls" {
  description = "Map of project key to runtime base URL inferred from residency/domain rules."
  value       = try(local.effective_outputs.project_runtime_base_urls, {})
}

output "last_reconcile_report_path" {
  description = "Last JSON report produced by plan/apply in this module execution context."
  value = local.apply_report_json != null ? var.report_output_path : (
    local.plan_report_json != null ? local.resolved_plan_output_path : null
  )
}

output "last_summary" {
  description = "Summary object from the latest plan or apply report."
  value       = try(local.effective_report.summary, null)
}
