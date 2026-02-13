# azure_foundation module

Azure landing-zone baseline for OpenAI Admin API automation.

## Included baseline

- Resource group (optional create or reuse)
- User-assigned managed identity for CI/CD
- Key Vault for admin key + one-time service-account key storage
- Workload identity federation for GitHub Actions and Azure DevOps
- Optional private networking baseline (VNet, private endpoints, DNS zones)
- Optional Azure OpenAI account + deployment
  - Native `azurerm` resources by default
  - Optional Azure Verified Module path (`use_external_avm_module = true`)
  - Optional `azapi_resource` deployment fallback for preview-only properties

## Notes

- This module does not accept raw `OPENAI_ADMIN_KEY` values to avoid writing secrets into Terraform state.
- Populate the `openai-admin-key` secret out-of-band (for example via Azure CLI, portal, or pipeline secret task).
- Azure OpenAI deployment defaults are placeholders and should be customized per subscription/model availability.
- When using the AVM path, pin and test the AVM version in your environment.
