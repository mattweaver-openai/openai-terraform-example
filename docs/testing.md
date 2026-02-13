# Testing strategy

## Unit tests (`openai-admin-runner/tests`)

- schema validation rules
- secret redaction behavior
- Key Vault URI/resource parsing
- reconciliation service-account key write behavior
- admin API key one-time value capture/write behavior
- authoritative reconciliation deletes/unassign paths
- SCIM/existing-id matching behavior
- exporter file generation (JSON/CSV)

Run:

```bash
PYTHONPATH=openai-admin-runner/src python3 -m unittest discover -s openai-admin-runner/tests -v
```

## Integration tests (recommended in sandbox org)

1. Create isolated project namespace
2. Run `plan` then `apply`
3. Re-run `apply` and verify no-op summary
4. Validate Key Vault secret write path
5. Validate usage + audit export files

## Negative test scenarios

- missing admin permissions
- duplicate names/keys in desired-state
- archived project mutation attempts
- missing rate-limit IDs for update
- no Key Vault writer while creating service accounts
