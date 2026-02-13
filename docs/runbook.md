# Operations runbook

## Prerequisites

- OpenAI org admin key available in CI secret store or Key Vault
- Azure workload identity configured for CI
- Desired-state file approved in Git

## Standard change flow

1. Update desired-state in PR.
2. CI runs schema validation + runner plan + terraform plan.
3. Reviewer checks:
   - drift summary counts
   - expected project/group/role/service-account actions
   - no unexpected deletes/archives
4. Approve and apply.
5. CI runs post-apply drift check and audit/usage export.

## Emergency rollback

- Prefer declarative rollback by reverting Git commit and re-applying.
- Avoid direct console edits to OpenAI admin objects unless break-glass.
- If break-glass occurs, run immediate `plan` and reconcile back to desired-state.

## Guardrails

- Keep `allow_archive=false` and `prune=false` in prod until stable cycles completed.
- Keep reconciliation strategies at `additive` initially; enable `authoritative` only after observing stable drift reports.
- Use `users_exceptions` only for temporary exceptions.
- Keep AAD/SCIM groups as source of truth.

## Incident triage checklist

- Is admin key valid and unexpired?
- Do runner logs show 401/403/429?
- Did Key Vault permissions change?
- Did desired-state introduce unknown role/group references?
- Are OpenAI endpoints reachable from runner network path?
