# Architecture

## Core pattern

- **Terraform = orchestration plane**
- **openai-admin-runner = reconciliation plane**

Terraform is responsible for:

- Azure landing-zone resources (identity, Key Vault, optional network and Azure OpenAI)
- invoking reconciliation at plan/apply checkpoints
- keeping only redacted operational metadata in state outputs

Runner is responsible for:

- OpenAI organization/project desired-state reconciliation
- deterministic dependency ordering
- drift reports (machine-readable JSON)
- usage + audit exports for FinOps/SIEM ingestion
- additive/authoritative reconciliation semantics per membership/binding object type

## Reconciliation order

1. Organization roles
2. Organization groups
3. Organization group memberships
4. Organization role bindings
5. Projects
6. Project roles
7. Project memberships (groups, explicit user exceptions)
8. Project role bindings
9. Service accounts (one-time key capture to Key Vault)
10. Rate limits
11. Project API key deletion queue
12. Admin API key inventory (mutations opt-in)

## Security model

- Admin key is read from:
  - `OPENAI_ADMIN_KEY` env var, or
  - `OPENAI_ADMIN_KEY_SECRET_URI` in Azure Key Vault
- Service-account key material is never persisted in Terraform state.
- Runner report values are redacted before persistence.
- Admin API key create operations require `key_vault_secret_name` and are blocked unless a Key Vault writer is configured.

## Residency enforcement

- Desired state carries `residency` and `runtime_domain_prefix`.
- Runner computes expected domain prefix per residency and warns on mismatch when `enforce_domain_prefix=true`.
- Project runtime endpoint map is output as `project_runtime_base_urls`.

## Drift strategy controls

- Default mode is `additive` (only add/update desired objects).
- `authoritative` mode is available for:
  - `organization.users`
  - `organization.role_bindings`
  - `projects[].groups`
  - `projects[].users_exceptions`
  - `projects[].role_bindings`
- In `authoritative`, unmanaged assignments in those scopes are removed/unassigned when supported by API endpoints.
- `organization.groups[].existing_id` and `projects[].existing_id` can pin matching to stable IDs before name fallback.

## CI/CD integration

- Shared command path: `scripts/run_reconcile.sh`
- Pipeline stages:
  - schema validate
  - runner plan
  - terraform plan
  - approval
  - terraform apply
  - post-apply drift check
  - usage/audit export artifact publish
