# Terraform Access-Management Feature Gap Analysis (OpenAI vs MSFT/Google/Others)

Date: 2026-02-12

## Scope
This compares the current implementation in this repository against mature Terraform-based access-management patterns from Microsoft, Google Cloud, and other major providers.

Current implementation baseline was taken from:
- `openai-admin-runner/src/openai_admin_runner/reconciler.py`
- `openai-admin-runner/src/openai_admin_runner/api_client.py`
- `terraform/modules/openai_admin_reconcile/main.tf`
- `terraform/modules/azure_foundation/main.tf`

## Current Project Capability (As Implemented)
- Terraform orchestrates reconciliation via `external` + `terraform_data` + `local-exec` (not native resource graph for OpenAI objects).
- Runner supports plan/apply for org/project roles, groups, bindings, project memberships, service accounts, rate-limit updates, selected API-key/admin-key operations, usage/audit export.
- One-time service-account keys are written to Azure Key Vault and redacted in runner report outputs.
- Drift detection exists as runner plan summary, but not as native Terraform per-resource state.
- `scim_external_id` is validated in schema but not used during reconciliation logic (inference from code inspection).

## External Benchmark Findings

### Microsoft / Azure / Entra
- AzureAD provider supports groups, group membership, directory role assignment, service principals, and credential lifecycle resources.
- AzureRM supports custom role definitions and role assignments across scopes, plus federated identity credentials for workload/OIDC auth.
- AzureRM and AzureAD provider docs include explicit OIDC support for GitHub Actions and Azure DevOps environment variables.
- Microsoft Graph Terraform provider (`msgraph`) claims broad endpoint coverage but is still PREVIEW.

### Google Cloud
- IAM model is explicit and composable: authoritative policy, authoritative binding, non-authoritative member, plus audit config per service.
- Custom roles are first-class resources at org and project scope.
- Cloud Identity groups/memberships and Workload Identity Pools/Providers are first-class resources.
- Provider supports service-account impersonation and external credentials (WIF) with clear precedence rules.

### AWS
- IAM roles/policies/groups/users/keys and Identity Store memberships are first-class resources with import support.
- Provider supports AssumeRole + web identity federation/OIDC natively in provider configuration.
- CloudTrail is first-class for audit/event export pipelines.

### Databricks (SaaS benchmark)
- SCIM-like identities (users/groups/service principals) are first-class; group-member resources are explicit.
- Account-level `databricks_access_control_rule_set` is authoritative for permissions and resets out-of-band drift.
- Token/secret resources expose explicit rotation patterns and sensitive attributes.

### GitHub (SaaS benchmark)
- Native resources for org/team/user access models, IdP team sync mappings, custom org roles, and organization secrets.
- Secrets resources include drift-handling patterns (`lifecycle ignore_changes`) for controlled out-of-band changes.

## Gap Matrix

| Feature area | Current OpenAI project | Mature provider pattern | Gap |
|---|---|---|---|
| Access objects as native Terraform resources | Runner + `local-exec` orchestration | First-class resources (`azuread_group`, `google_project_iam_*`, `aws_iam_role`, etc.) | High |
| Terraform state fidelity for managed access objects | Summary JSON only; no per-object TF state for OpenAI objects | Per-resource state/import/lifecycle | High |
| Full CRUD for bindings/memberships | Mostly create/update; limited unassign/delete in several paths | Explicit authoritative/non-authoritative resources + delete semantics | High |
| Import existing estate into desired-state workflow | No import primitive for OpenAI objects in TF | Widespread `import` support (Azure/GCP/AWS/GitHub/Databricks) | High |
| SCIM/IdP group identity linkage | `scim_external_id` currently unused in reconciler | Explicit IdP/SCIM mappings (GitHub team sync, Databricks SCIM) | High |
| CI auth without long-lived secrets | Uses admin API key (env or Key Vault secret URI) | Native OIDC/WIF in provider auth (Azure/GCP/AWS/Databricks) | High |
| Secrets/key lifecycle ergonomics | Service-account key capture to Key Vault; rotation mostly replacement/manual | Native rotation-friendly resources and sensitivity controls | Medium |
| Drift control semantics | Runner plan summary + optional prune/archive | Provider-native authoritative patterns with fine-grained control | Medium |
| Policy/guardrail integration | Basic YAML validation and pipeline gates | Rich policy-as-code and IAM-modeled constraints | Medium |
| Cost/audit extraction richness | Good start (`/organization/costs`, `/organization/usage/*`, `/organization/audit_logs`) | Cloud-native logging/accounting resources deeply integrated | Medium |
| Residency/policy enforcement | Convention checks (prefix/residency) in runner, warnings | Resource/policy-native controls where available | Medium |

## Priority Recommendations

### P0 (close enterprise-risk gaps first)
1. Add explicit authoritative modes per object type (`authoritative`, `additive`) and implement missing unassign/delete paths for role bindings and memberships.
2. Implement stable object identity mapping (e.g., state file or mapping cache) so drift and rename semantics are deterministic.
3. Add OIDC-based secretless auth path for runner execution (GitHub/Azure DevOps) to reduce dependency on long-lived admin keys.
4. Wire `scim_external_id` into reconciliation matching logic (prefer ID-based resolution over name-only).

## Implemented now (2026-02-13)

The following recommendations are now implemented in this repository:

1. `additive` vs `authoritative` strategy controls were added and enforced for:
   - `organization.users`
   - `organization.role_bindings`
   - `projects[].groups`
   - `projects[].users_exceptions`
   - `projects[].role_bindings`
2. Missing delete/unassign reconciliation paths were added where current Admin APIs support them.
3. `scim_external_id` is now used as a primary matching key for groups (with fallback to name).
4. Optional stable-ID matching was added:
   - `organization.groups[].existing_id`
   - `projects[].existing_id`
5. Project/group rename drift is now reconciled through update calls where supported.

Still platform/API-constrained or future work:

1. Native Terraform resource/state semantics (import/lifecycle graph) require an official/custom provider approach.
2. Secretless OpenAI admin authentication via OIDC/WIF remains dependent on OpenAI auth model evolution.
3. Full estate bootstrap/import generation remains a separate enhancement.

### P1
1. Add import/bootstrap command to discover existing OpenAI org/project config and generate desired-state YAML + mapping artifacts.
2. Add key lifecycle policies (rotation windows, deactivation queues, stale-key alerts, break-glass constraints).
3. Add policy checks for naming/residency/allowed roles before apply (deny on violation).

### P2
1. Add optional per-resource reconciliation parallelism with backpressure.
2. Add richer audit lineage (correlation IDs from runner to pipeline run IDs and SIEM records).
3. Add typed plan output contracts suitable for approvals (risk scoring by change class).

## Practical Interpretation
- The current architecture is a good phase-1 bootstrap and already stronger than ad-hoc scripting.
- The largest gap versus mature Terraform ecosystems is **not API coverage**, but **provider-grade state semantics** (resource identity, import, lifecycle, authoritative behavior controls, and secretless auth ergonomics).
- Short-term wins should focus on P0 items before widening the API surface.

## Key Sources

### OpenAI
- OpenAI API reference overview: https://platform.openai.com/docs/api-reference/overview
- OpenAI RBAC guide: https://platform.openai.com/docs/guides/rbac
- OpenAI data controls: https://platform.openai.com/docs/guides/your-data
- OpenAI OpenAPI via MCP (`list_api_endpoints`, `get_openapi_spec`) for `/organization/projects`, `/organization/groups`, `/organization/roles`, `/organization/admin_api_keys`, `/organization/audit_logs`, `/organization/costs`, `/organization/usage/completions`

### Microsoft / Azure
- AzureAD provider docs (`group`, `group_member`, `directory_role_assignment`, `service_principal_password`): https://github.com/hashicorp/terraform-provider-azuread
- AzureRM provider docs (`role_definition`, `role_assignment`, `federated_identity_credential`, `key_vault_secret`): https://github.com/hashicorp/terraform-provider-azurerm
- Microsoft Graph Terraform overview: https://learn.microsoft.com/en-us/graph/templates/terraform/overview-terraform-for-graph
- Microsoft Graph Terraform v1.0 reference overview: https://learn.microsoft.com/en-us/graph/templates/terraform/reference/v1.0/overview

### Google Cloud
- Google provider IAM docs (`google_project_iam*`, custom roles, service accounts, Cloud Identity, WIF pool/provider): https://github.com/hashicorp/terraform-provider-google
- Google provider auth reference (ADC, impersonation, external credentials/WIF): https://github.com/hashicorp/terraform-provider-google/blob/main/website/docs/guides/provider_reference.html.markdown

### AWS
- AWS provider IAM/Identity docs (`aws_iam_*`, `aws_identitystore_*`): https://github.com/hashicorp/terraform-provider-aws
- AWS provider auth reference (assume role, web identity/OIDC): https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/index.html.markdown
- CloudTrail resource docs: https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/cloudtrail.html.markdown

### Other SaaS benchmarks
- Databricks provider docs (SCIM resources, authoritative rule sets, tokens/secrets, OIDC/WIF auth): https://github.com/databricks/terraform-provider-databricks
- GitHub provider docs (team sync IdP mapping, org custom roles, org secrets): https://github.com/integrations/terraform-provider-github
