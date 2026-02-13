# OpenAI Admin API Terraform Blueprint

Terraform-first blueprint for managing OpenAI API Platform Admin resources declaratively, without waiting for an official Terraform provider.

## Goals

- Keep Terraform as the control plane.
- Reconcile OpenAI organization/project state via an idempotent Python runner (`openai-admin-runner`).
- Align with Azure enterprise patterns (Key Vault, workload identity federation, optional Azure OpenAI infra).
- Support both GitHub Actions and Azure DevOps with one shared reconciliation entrypoint.

## Repository layout

- `terraform/modules/openai_admin_reconcile`: Terraform wrapper that invokes runner plan/apply
- `terraform/modules/azure_foundation`: Azure identity/Key Vault/networking baseline (+ optional Azure OpenAI)
- `terraform/environments/dev`, `terraform/environments/prod`: deployable stacks
- `openai-admin-runner`: API reconciliation engine + tests
- `config`: desired-state and cost-center map source files
- `pipelines`: CI/CD templates for GitHub Actions and Azure DevOps
- `customer-blueprint`: sanitized customer-facing examples and runbooks
- `docs`: implementation and operations documentation

## Quick start

1. Create Python environment and install runner:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ./openai-admin-runner
```

2. Validate desired-state config:

```bash
python ./scripts/validate_desired_state.py --config ./config/openai-admin.desired-state.v1.yaml
```

3. Run a dry plan:

```bash
OPENAI_ADMIN_KEY=... ./scripts/run_reconcile.sh plan \
  --config ./config/openai-admin.desired-state.v1.yaml \
  --out ./reports/dev/local-plan.json
```

4. Deploy Terraform dev stack:

```bash
cd ./terraform/environments/dev
terraform init
terraform plan -var-file=terraform.tfvars
terraform apply -var-file=terraform.tfvars
```

## Rollout defaults

- Dev: apply enabled
- Prod: plan-only by default (`enable_apply_stage=false`)
- Archive/prune: disabled by default; enable only after stable cycles
- Membership/binding reconciliation defaults to `additive`; opt into `authoritative` per section in desired-state YAML
- Keep `OPENAI_ADMIN_KEY` out of Terraform state: store it in Key Vault out-of-band and pass only the secret URI.

## Source references

- OpenAI RBAC: <https://platform.openai.com/docs/guides/rbac>
- OpenAI data controls/residency: <https://platform.openai.com/docs/guides/your-data>
- OpenAI API reference overview: <https://platform.openai.com/docs/api-reference/overview>
- Azure AVM Cognitive Services module: <https://github.com/Azure/terraform-azurerm-avm-res-cognitiveservices-account>
- Azure AzAPI docs: <https://learn.microsoft.com/azure/developer/terraform/azapi/overview-azapi-provider>
