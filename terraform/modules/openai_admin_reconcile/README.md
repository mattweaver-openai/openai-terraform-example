# openai_admin_reconcile module

Terraform orchestration module for `openai-admin-runner`.

## What it does

- Runs `openai-admin-runner plan` during `terraform plan`/`terraform apply` via `data.external`.
- Runs `openai-admin-runner apply` during `terraform apply` via `terraform_data` + `local-exec`.
- Exposes reconciler outputs (project IDs, service-account IDs, Key Vault secret names) from generated report files.

## Security model

- `OPENAI_ADMIN_KEY` is expected to be supplied by CI secret store at runtime.
- `openai_admin_key_secret_uri` can be used to fetch the admin key from Azure Key Vault.
- Secret material is never passed as CLI args.

## Required runtime dependencies

- `python3`
- `openai-admin-runner` available in `PATH` (or set `runner_command`)

## Example

```hcl
module "openai_admin_reconcile" {
  source = "../../modules/openai_admin_reconcile"

  desired_state_path          = "${path.root}/../../../config/openai-admin.desired-state.v1.yaml"
  report_output_path          = "${path.root}/../../../reports/dev/reconcile-report.json"
  openai_admin_key_secret_uri = module.azure_foundation.openai_admin_key_secret_uri
  openai_base_url             = "https://api.openai.com/v1"
  allow_archive               = false
  prune                       = false
  key_vault_id                = module.azure_foundation.key_vault_id
}
```
