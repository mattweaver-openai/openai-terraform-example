terraform {
  required_providers {
    external = {
      source  = "hashicorp/external"
      version = ">= 2.3.0"
    }
  }
}

locals {
  resolved_plan_output_path = coalesce(var.plan_output_path, "${var.report_output_path}.plan.json")
  runner_working_dir        = coalesce(var.runner_working_dir, path.root)

  runner_environment = {
    OPENAI_BASE_URL             = var.openai_base_url
    OPENAI_ADMIN_KEY_SECRET_URI = coalesce(var.openai_admin_key_secret_uri, "")
    KEY_VAULT_ID                = coalesce(var.key_vault_id, "")
    KEY_VAULT_URL               = coalesce(var.key_vault_url, "")
  }

  apply_key_vault_args = compact([
    var.key_vault_id != null ? "--key-vault-id ${jsonencode(var.key_vault_id)}" : "",
    var.key_vault_url != null ? "--key-vault-url ${jsonencode(var.key_vault_url)}" : "",
  ])

  plan_report_json  = try(jsondecode(file(local.resolved_plan_output_path)), null)
  apply_report_json = try(jsondecode(file(var.report_output_path)), null)

  effective_report = local.apply_report_json != null ? local.apply_report_json : (
    local.plan_report_json != null ? local.plan_report_json : {}
  )

  effective_outputs = try(local.effective_report.outputs, {})
}

data "external" "openai_admin_plan" {
  count = var.enable_plan_stage ? 1 : 0

  program = ["python3", "${path.module}/scripts/external_plan.py"]

  query = {
    runner_command              = var.runner_command
    desired_state_path          = var.desired_state_path
    plan_output_path            = local.resolved_plan_output_path
    allow_archive               = tostring(var.allow_archive)
    prune                       = tostring(var.prune)
    allow_admin_key_write       = tostring(var.allow_admin_key_write)
    openai_base_url             = var.openai_base_url
    openai_admin_key_secret_uri = coalesce(var.openai_admin_key_secret_uri, "")
    key_vault_id                = coalesce(var.key_vault_id, "")
    key_vault_url               = coalesce(var.key_vault_url, "")
    runner_working_dir          = local.runner_working_dir
  }
}

resource "terraform_data" "openai_admin_apply" {
  count = var.enable_apply_stage ? 1 : 0

  input = {
    desired_state_hash    = filemd5(var.desired_state_path)
    allow_archive         = var.allow_archive
    prune                 = var.prune
    allow_admin_key_write = var.allow_admin_key_write
    openai_base_url       = var.openai_base_url
    key_vault_id          = var.key_vault_id
    key_vault_url         = var.key_vault_url
    plan_report_path      = local.resolved_plan_output_path
    plan_status           = try(data.external.openai_admin_plan[0].result.status, "not-run")
  }

  provisioner "local-exec" {
    interpreter = ["/bin/bash", "-lc"]

    command = join(" ", compact([
      jsonencode(var.runner_command),
      "apply",
      "--config",
      jsonencode(var.desired_state_path),
      "--report",
      jsonencode(var.report_output_path),
      "--allow-archive=${var.allow_archive}",
      "--prune=${var.prune}",
      "--allow-admin-key-write=${var.allow_admin_key_write}",
      join(" ", local.apply_key_vault_args),
    ]))

    environment = local.runner_environment
    working_dir = local.runner_working_dir
  }
}
