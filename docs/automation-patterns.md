# Automation patterns

These patterns are intended for customer support/platform operations teams.

## Pattern 1: New workload onboarding (30 minutes)

Inputs:

- workload name
- environment (nonprod/prod)
- cost center/WBS
- AAD/SCIM group IDs
- required model + rate limits

Automation:

1. Generate project block in desired-state YAML from template.
2. Generate service-account secret naming convention.
3. Update `cost-center-map.yaml`.
4. Run `plan` and post JSON + human summary to PR.
5. Require approval for prod applies.

## Pattern 2: Access request via group mapping

Inputs:

- target project
- AAD group object ID
- role level (`member`/`viewer` or custom role)

Automation:

1. Ensure org group exists (SCIM external id bound).
2. Add/adjust project group membership block.
3. Re-run runner plan and attach drift report.
4. Apply after approval.

## Pattern 3: Monthly FinOps export

Automation:

1. Schedule usage export (`export-usage`) with project/API-key granularity.
2. Join export with `cost-center-map.yaml`.
3. Publish CSV/JSON to FinOps data lake/Snowflake/Power BI.

## Pattern 4: Quarterly service-account key hygiene

Automation:

1. Detect service accounts marked `rotate: true`.
2. Create replacement service account.
3. Store one-time key in Key Vault.
4. Trigger downstream rollout to refresh runtime secret references.
5. Disable/remove old service account in controlled window.

## Pattern 5: Compliance and audit delivery

Automation:

1. Nightly `export-audit` into immutable storage.
2. Forward artifacts to SIEM.
3. Alert on high-risk admin operations (role create/delete, project archive, admin key create/delete).
