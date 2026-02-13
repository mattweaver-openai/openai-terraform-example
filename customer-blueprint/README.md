# Customer blueprint pack

Customer-safe artifacts derived from the same repo used for internal implementation.

## Included

- `openai-admin.desired-state.small.yaml`
- `openai-admin.desired-state.medium.yaml`
- `openai-admin.desired-state.enterprise.yaml`
- `azure-to-openai-control-map.md`
- `onboarding-runbook.md`

## Usage

1. Start with the closest size template.
2. Fill in SCIM group IDs and project naming conventions.
3. Choose reconciliation strategy per section (`additive` default; `authoritative` when you want automatic removals).
4. Map each project to internal cost center in your local FinOps table.
5. Run runner `plan` first and review drift.
6. Apply using your CI approval process.
