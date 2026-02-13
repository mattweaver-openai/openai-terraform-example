# Terraform layout

- `modules/openai_admin_reconcile`: Terraform orchestration wrapper around `openai-admin-runner`
- `modules/azure_foundation`: Azure landing-zone baseline (Key Vault, identity federation, optional Azure OpenAI)
- `environments/dev`: dev stack composition
- `environments/prod`: prod stack composition

## Typical flow

1. Export Azure auth (`az login` or workload identity federation).
2. Ensure `openai-admin-runner` is available (`pip install -e ./openai-admin-runner`).
3. Run in environment folder:

```bash
terraform init
terraform plan -var-file=terraform.tfvars
terraform apply -var-file=terraform.tfvars
```

`OPENAI_ADMIN_KEY` should come from CI secret injection, or set `openai_admin_key_secret_uri` so the runner can fetch it from Key Vault.

Recommended: store `OPENAI_ADMIN_KEY` in Key Vault out-of-band and reference its URI (`.../secrets/openai-admin-key`) from Terraform variables or module outputs.
