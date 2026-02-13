# Onboarding runbook (target: <30 minutes)

## Inputs required

- Workload name and environment
- Owning AAD/SCIM group IDs
- Cost center / WBS identifier
- Required model and initial rate limits

## Steps

1. Copy one of the desired-state templates.
2. Add/update org group entries with `scim_external_id` values.
3. Add a project block:
   - key + name
   - residency (`eu` default)
   - group memberships
   - service account + Key Vault secret name
   - initial rate limits
4. Update cost-center mapping table (`cost-center-map.yaml` equivalent in your environment).
5. Run `plan` and review actions.
6. Run `apply` after approval.
7. Confirm:
   - project exists
   - group bindings are correct
   - service-account secret exists in Key Vault
   - post-apply plan is no-op

## Rollback

- Revert desired-state changes in Git.
- Re-run apply.
