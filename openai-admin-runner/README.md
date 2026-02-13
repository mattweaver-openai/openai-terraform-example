# openai-admin-runner

Idempotent reconciliation runner for OpenAI Admin APIs.

## Commands

- `openai-admin-runner plan --config <path> --out <json>`
- `openai-admin-runner apply --config <path> --report <json> --allow-archive=<bool> --prune=<bool>`
- `openai-admin-runner export-usage --start <unix> --end <unix> --out <csv|json>`
- `openai-admin-runner export-audit --start <unix> --end <unix> --out <json>`

## Auth

Set one of:

- `OPENAI_ADMIN_KEY`
- `OPENAI_ADMIN_KEY_SECRET_URI` (Key Vault secret URI)

Optional:

- `OPENAI_BASE_URL` (default: `https://api.openai.com/v1`)
- `KEY_VAULT_ID` or `KEY_VAULT_URL` for writing one-time service account keys

## Desired-state reconciliation controls

- `organization.users_strategy`: `additive` (default) or `authoritative`
- `organization.role_bindings_strategy`: `additive` (default) or `authoritative`
- `projects[].groups_strategy`: `additive` (default) or `authoritative`
- `projects[].users_exceptions_strategy`: `additive` (default) or `authoritative`
- `projects[].role_bindings_strategy`: `additive` (default) or `authoritative`
- `organization.groups[].existing_id` and `projects[].existing_id`: optional stable ID matching to avoid name-only resolution
- `organization.admin_api_keys[].op=create` requires `key_vault_secret_name`; runner refuses key creation unless key material can be stored in Key Vault
