# Azure to OpenAI control map

| Azure control pattern | OpenAI Admin API pattern | Notes / gaps |
|---|---|---|
| Subscription / Resource Group boundary | OpenAI project boundary | Project is the primary allocation and policy unit |
| Azure AD groups + RBAC assignments | OpenAI groups + role bindings | Use SCIM/AAD IDs as source of truth |
| Key Vault secret lifecycle | Service-account key one-time capture -> Key Vault secret | Key returned once at create time |
| Azure Policy / Landing zone guardrails | Centralized project provisioning + desired-state checks | Enforce naming + residency in automation |
| Cost tags on resources | Project naming convention + cost-center map + usage export | OpenAI project tags are not available as first-class chargeback tags |
| Private endpoint / network logs | Enterprise proxy + audit log export | For ChatGPT workloads use Compliance APIs/log exports |
| Deployment templates (ARM/Bicep/Terraform) | Desired-state YAML + reconciliation runner | Equivalent IaC control without native provider |

## Recommended defaults

- `residency_default: eu`
- Dedicated service account per workload
- No per-user assignments except temporary exception workflow
- `allow_archive=false` and `prune=false` until stable operations are proven
