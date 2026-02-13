# Pipeline templates

- `github-actions/openai-admin-reconcile.yml`: workflow_dispatch template for GitHub Actions
- `azure-devops/openai-admin-reconcile.yml`: staged pipeline for Azure DevOps

Both templates follow the same lifecycle:

1. Validate desired-state schema and Terraform
2. Terraform plan (includes runner dry-run plan via module external data)
4. Approval gate
5. Terraform apply
6. Post-apply drift check
7. Audit/usage artifact export

Pipeline-specific inputs to set before use:

- GitHub Actions:
  - `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `OPENAI_ADMIN_KEY` secrets
  - optional repo variable `TF_BACKEND_ARGS` for `terraform init` backend parameters
- Azure DevOps:
  - `azureServiceConnection`, `azureTenantId`, and `OPENAI_ADMIN_KEY`
  - optional `tfBackendArgs` variable for `terraform init` backend parameters
