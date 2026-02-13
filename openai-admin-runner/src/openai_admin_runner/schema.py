from __future__ import annotations

from dataclasses import dataclass
from typing import Any

RESIDENCY_PREFIX = {
    "eu": "eu.api.openai.com",
    "us": "us.api.openai.com",
    "au": "au.api.openai.com",
    "ca": "ca.api.openai.com",
    "jp": "jp.api.openai.com",
    "in": "in.api.openai.com",
    "sg": "sg.api.openai.com",
    "kr": "kr.api.openai.com",
    "gb": "gb.api.openai.com",
    "ae": "ae.api.openai.com",
}
VALID_RECONCILE_STRATEGIES = {"additive", "authoritative"}


@dataclass
class SchemaError:
    path: str
    message: str


class SchemaValidationError(Exception):
    def __init__(self, errors: list[SchemaError]):
        self.errors = errors
        detail = "\n".join(f"{e.path}: {e.message}" for e in errors)
        super().__init__(f"Invalid desired state config:\n{detail}")


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _ensure_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _validate_string_list(*, values: list[Any], path: str, errors: list[SchemaError]) -> None:
    for idx, value in enumerate(values):
        if not _is_non_empty_str(value):
            errors.append(SchemaError(f"{path}[{idx}]", "must be a non-empty string"))


def _validate_reconcile_strategy(*, value: Any, path: str, errors: list[SchemaError]) -> None:
    if not _is_non_empty_str(value):
        errors.append(SchemaError(path, "must be 'additive' or 'authoritative'"))
        return
    if value not in VALID_RECONCILE_STRATEGIES:
        errors.append(SchemaError(path, "must be 'additive' or 'authoritative'"))


def resolve_residency_prefix(residency: str | None, org_default_prefix: str) -> str:
    if not residency:
        return org_default_prefix
    return RESIDENCY_PREFIX.get(residency.lower(), org_default_prefix)


def normalize_config(raw: dict[str, Any]) -> dict[str, Any]:
    config = dict(raw)
    org = dict(config.get("organization") or {})

    org.setdefault("residency_default", "eu")
    org.setdefault("domain_prefix_default", resolve_residency_prefix(org.get("residency_default"), "eu.api.openai.com"))
    org["groups"] = _ensure_list(org.get("groups"))
    org["roles"] = _ensure_list(org.get("roles"))
    org["role_bindings"] = _ensure_list(org.get("role_bindings"))
    org.setdefault("role_bindings_strategy", "additive")
    org["users"] = _ensure_list(org.get("users"))
    org.setdefault("users_strategy", "additive")
    org["protected_projects"] = _ensure_list(org.get("protected_projects"))
    org["admin_api_keys"] = _ensure_list(org.get("admin_api_keys"))
    config["organization"] = org

    projects = _ensure_list(config.get("projects"))
    normalized_projects: list[dict[str, Any]] = []
    for project in projects:
        p = dict(project)
        p.setdefault("residency", org["residency_default"])
        p.setdefault("enforce_domain_prefix", True)
        p.setdefault("runtime_domain_prefix", resolve_residency_prefix(p.get("residency"), org["domain_prefix_default"]))
        p["groups"] = _ensure_list(p.get("groups"))
        p["users_exceptions"] = _ensure_list(p.get("users_exceptions"))
        p["service_accounts"] = _ensure_list(p.get("service_accounts"))
        p["rate_limits"] = _ensure_list(p.get("rate_limits"))
        p["roles"] = _ensure_list(p.get("roles"))
        p["role_bindings"] = _ensure_list(p.get("role_bindings"))
        p.setdefault("role_bindings_strategy", "additive")
        p["project_api_keys_delete"] = _ensure_list(p.get("project_api_keys_delete"))
        p.setdefault("groups_strategy", "additive")
        p.setdefault("users_exceptions_strategy", "additive")
        normalized_projects.append(p)

    config["projects"] = normalized_projects
    config.setdefault("schema_version", "v1")
    return config


def validate_config(config: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_config(config)
    errors: list[SchemaError] = []

    if normalized.get("schema_version") != "v1":
        errors.append(SchemaError("schema_version", "must be 'v1'"))

    org = normalized.get("organization")
    if not isinstance(org, dict):
        errors.append(SchemaError("organization", "must be an object"))
        raise SchemaValidationError(errors)

    if not _is_non_empty_str(org.get("residency_default")):
        errors.append(SchemaError("organization.residency_default", "must be a non-empty string"))

    if not _is_non_empty_str(org.get("domain_prefix_default")):
        errors.append(SchemaError("organization.domain_prefix_default", "must be a non-empty string"))

    _validate_string_list(values=org.get("protected_projects", []), path="organization.protected_projects", errors=errors)
    _validate_reconcile_strategy(
        value=org.get("users_strategy"),
        path="organization.users_strategy",
        errors=errors,
    )
    _validate_reconcile_strategy(
        value=org.get("role_bindings_strategy"),
        path="organization.role_bindings_strategy",
        errors=errors,
    )

    group_keys: set[str] = set()
    group_names: set[str] = set()
    group_ids: set[str] = set()
    group_scim_external_ids: set[str] = set()
    for idx, group in enumerate(org.get("groups", [])):
        path = f"organization.groups[{idx}]"
        key = group.get("key")
        name = group.get("name")
        if not _is_non_empty_str(key):
            errors.append(SchemaError(f"{path}.key", "must be a non-empty string"))
        if not _is_non_empty_str(name):
            errors.append(SchemaError(f"{path}.name", "must be a non-empty string"))

        if key in group_keys:
            errors.append(SchemaError(f"{path}.key", f"duplicate key '{key}'"))
        if name in group_names:
            errors.append(SchemaError(f"{path}.name", f"duplicate name '{name}'"))
        if "scim_external_id" in group and group.get("scim_external_id") is not None and not _is_non_empty_str(
            group.get("scim_external_id")
        ):
            errors.append(SchemaError(f"{path}.scim_external_id", "must be a non-empty string when set"))
        scim_external_id = group.get("scim_external_id")
        if _is_non_empty_str(scim_external_id):
            if scim_external_id in group_scim_external_ids:
                errors.append(SchemaError(f"{path}.scim_external_id", f"duplicate SCIM external ID '{scim_external_id}'"))
            group_scim_external_ids.add(scim_external_id)

        existing_id = group.get("existing_id")
        if existing_id is not None and not _is_non_empty_str(existing_id):
            errors.append(SchemaError(f"{path}.existing_id", "must be a non-empty string when set"))
        if _is_non_empty_str(existing_id):
            if existing_id in group_ids:
                errors.append(SchemaError(f"{path}.existing_id", f"duplicate existing_id '{existing_id}'"))
            group_ids.add(existing_id)
        group_keys.add(key)
        group_names.add(name)

    org_role_keys: set[str] = set()
    for idx, role in enumerate(org.get("roles", [])):
        path = f"organization.roles[{idx}]"
        key = role.get("key")
        scope = role.get("scope", "organization")
        if not _is_non_empty_str(key):
            errors.append(SchemaError(f"{path}.key", "must be a non-empty string"))
        if scope != "organization":
            errors.append(SchemaError(f"{path}.scope", "organization role scope must be 'organization'"))
        if key in org_role_keys:
            errors.append(SchemaError(f"{path}.key", f"duplicate key '{key}'"))
        org_role_keys.add(key)

        if not _is_non_empty_str(role.get("role_name")):
            errors.append(SchemaError(f"{path}.role_name", "must be a non-empty string"))

        permissions = role.get("permissions")
        if not isinstance(permissions, list) or not permissions:
            errors.append(SchemaError(f"{path}.permissions", "must be a non-empty list of permissions"))

    for idx, binding in enumerate(org.get("role_bindings", [])):
        path = f"organization.role_bindings[{idx}]"
        subject_type = binding.get("subject_type")
        if subject_type not in {"group", "user"}:
            errors.append(SchemaError(f"{path}.subject_type", "must be 'group' or 'user'"))
            continue

        if subject_type == "group" and not _is_non_empty_str(binding.get("subject_key")):
            errors.append(SchemaError(f"{path}.subject_key", "is required for group bindings"))
        if subject_type == "user" and not (
            _is_non_empty_str(binding.get("subject_user_id")) or _is_non_empty_str(binding.get("subject_email"))
        ):
            errors.append(SchemaError(f"{path}.subject_user_id", "user bindings require subject_user_id or subject_email"))

        role_key = binding.get("role_key")
        if not _is_non_empty_str(role_key):
            errors.append(SchemaError(f"{path}.role_key", "must be a non-empty string"))
        elif role_key not in org_role_keys:
            errors.append(SchemaError(f"{path}.role_key", f"references unknown role key '{role_key}'"))

    for idx, user_mapping in enumerate(org.get("users", [])):
        path = f"organization.users[{idx}]"
        has_user = _is_non_empty_str(user_mapping.get("user_id")) or _is_non_empty_str(user_mapping.get("email"))
        if not has_user:
            errors.append(SchemaError(f"{path}.user_id", "requires user_id or email"))
        if not _is_non_empty_str(user_mapping.get("group_key")):
            errors.append(SchemaError(f"{path}.group_key", "must be a non-empty string"))
        elif user_mapping.get("group_key") not in group_keys:
            errors.append(
                SchemaError(f"{path}.group_key", f"references unknown group key '{user_mapping.get('group_key')}'")
            )

    admin_api_key_names: set[str] = set()
    admin_api_key_ids: set[str] = set()
    admin_api_key_secret_names: set[str] = set()
    for idx, operation in enumerate(org.get("admin_api_keys", [])):
        path = f"organization.admin_api_keys[{idx}]"
        op = operation.get("op")
        if op not in {"create", "delete"}:
            errors.append(SchemaError(f"{path}.op", "must be 'create' or 'delete'"))
            continue

        name = operation.get("name")
        key_id = operation.get("id")
        if op == "create":
            if not _is_non_empty_str(name):
                errors.append(SchemaError(f"{path}.name", "is required for create operations"))
            elif name in admin_api_key_names:
                errors.append(SchemaError(f"{path}.name", f"duplicate admin API key create name '{name}'"))
            admin_api_key_names.add(name)

            secret_name = operation.get("key_vault_secret_name")
            if not _is_non_empty_str(secret_name):
                errors.append(SchemaError(f"{path}.key_vault_secret_name", "is required for create operations"))
            elif secret_name in admin_api_key_secret_names:
                errors.append(SchemaError(f"{path}.key_vault_secret_name", f"duplicate secret name '{secret_name}'"))
            admin_api_key_secret_names.add(secret_name)

        if op == "delete":
            if not (_is_non_empty_str(name) or _is_non_empty_str(key_id)):
                errors.append(SchemaError(f"{path}.id", "delete operations require id or name"))
            if _is_non_empty_str(key_id):
                if key_id in admin_api_key_ids:
                    errors.append(SchemaError(f"{path}.id", f"duplicate admin API key delete id '{key_id}'"))
                admin_api_key_ids.add(key_id)

    projects = normalized.get("projects", [])
    if not projects:
        errors.append(SchemaError("projects", "must contain at least one project"))

    project_keys: set[str] = set()
    project_names: set[str] = set()
    project_ids: set[str] = set()

    for p_idx, project in enumerate(projects):
        base = f"projects[{p_idx}]"
        p_key = project.get("key")
        p_name = project.get("name")

        if not _is_non_empty_str(p_key):
            errors.append(SchemaError(f"{base}.key", "must be a non-empty string"))
        if not _is_non_empty_str(p_name):
            errors.append(SchemaError(f"{base}.name", "must be a non-empty string"))

        if p_key in project_keys:
            errors.append(SchemaError(f"{base}.key", f"duplicate key '{p_key}'"))
        if p_name in project_names:
            errors.append(SchemaError(f"{base}.name", f"duplicate name '{p_name}'"))

        project_keys.add(p_key)
        project_names.add(p_name)

        existing_id = project.get("existing_id")
        if existing_id is not None and not _is_non_empty_str(existing_id):
            errors.append(SchemaError(f"{base}.existing_id", "must be a non-empty string when set"))
        if _is_non_empty_str(existing_id):
            if existing_id in project_ids:
                errors.append(SchemaError(f"{base}.existing_id", f"duplicate existing_id '{existing_id}'"))
            project_ids.add(existing_id)

        residency = project.get("residency")
        if not _is_non_empty_str(residency):
            errors.append(SchemaError(f"{base}.residency", "must be a non-empty string"))

        runtime_prefix = project.get("runtime_domain_prefix")
        if not _is_non_empty_str(runtime_prefix):
            errors.append(SchemaError(f"{base}.runtime_domain_prefix", "must be a non-empty string"))

        _validate_reconcile_strategy(
            value=project.get("groups_strategy"),
            path=f"{base}.groups_strategy",
            errors=errors,
        )
        _validate_reconcile_strategy(
            value=project.get("users_exceptions_strategy"),
            path=f"{base}.users_exceptions_strategy",
            errors=errors,
        )
        _validate_reconcile_strategy(
            value=project.get("role_bindings_strategy"),
            path=f"{base}.role_bindings_strategy",
            errors=errors,
        )

        project_role_keys: set[str] = set()
        for r_idx, role in enumerate(project.get("roles", [])):
            r_path = f"{base}.roles[{r_idx}]"
            r_key = role.get("key")
            if not _is_non_empty_str(r_key):
                errors.append(SchemaError(f"{r_path}.key", "must be a non-empty string"))
            if r_key in project_role_keys:
                errors.append(SchemaError(f"{r_path}.key", f"duplicate key '{r_key}' in project"))
            project_role_keys.add(r_key)

            if role.get("scope", "project") != "project":
                errors.append(SchemaError(f"{r_path}.scope", "project role scope must be 'project'"))
            if not _is_non_empty_str(role.get("role_name")):
                errors.append(SchemaError(f"{r_path}.role_name", "must be a non-empty string"))
            if not isinstance(role.get("permissions"), list) or not role.get("permissions"):
                errors.append(SchemaError(f"{r_path}.permissions", "must be a non-empty list"))

        for b_idx, binding in enumerate(project.get("role_bindings", [])):
            b_path = f"{base}.role_bindings[{b_idx}]"
            subject_type = binding.get("subject_type")
            if subject_type not in {"group", "user"}:
                errors.append(SchemaError(f"{b_path}.subject_type", "must be 'group' or 'user'"))
                continue
            if subject_type == "group" and not _is_non_empty_str(binding.get("subject_key")):
                errors.append(SchemaError(f"{b_path}.subject_key", "is required for group bindings"))
            if subject_type == "user" and not (
                _is_non_empty_str(binding.get("subject_user_id")) or _is_non_empty_str(binding.get("subject_email"))
            ):
                errors.append(SchemaError(f"{b_path}.subject_user_id", "user bindings require subject_user_id or subject_email"))

            role_key = binding.get("role_key")
            if not _is_non_empty_str(role_key):
                errors.append(SchemaError(f"{b_path}.role_key", "must be a non-empty string"))
            elif role_key not in project_role_keys:
                errors.append(SchemaError(f"{b_path}.role_key", f"references unknown project role key '{role_key}'"))

        sa_keys: set[str] = set()
        secret_names: set[str] = set()
        for s_idx, service_account in enumerate(project.get("service_accounts", [])):
            s_path = f"{base}.service_accounts[{s_idx}]"
            sa_key = service_account.get("key")
            if not _is_non_empty_str(sa_key):
                errors.append(SchemaError(f"{s_path}.key", "must be a non-empty string"))
            if sa_key in sa_keys:
                errors.append(SchemaError(f"{s_path}.key", f"duplicate key '{sa_key}'"))
            sa_keys.add(sa_key)

            if not _is_non_empty_str(service_account.get("name")):
                errors.append(SchemaError(f"{s_path}.name", "must be a non-empty string"))
            if not _is_non_empty_str(service_account.get("key_vault_secret_name")):
                errors.append(SchemaError(f"{s_path}.key_vault_secret_name", "must be a non-empty string"))
            secret_name = service_account.get("key_vault_secret_name")
            if secret_name in secret_names:
                errors.append(SchemaError(f"{s_path}.key_vault_secret_name", f"duplicate secret name '{secret_name}'"))
            secret_names.add(secret_name)

        for g_idx, group in enumerate(project.get("groups", [])):
            g_path = f"{base}.groups[{g_idx}]"
            group_key = group.get("group_key")
            if not _is_non_empty_str(group_key):
                errors.append(SchemaError(f"{g_path}.group_key", "must be a non-empty string"))
            elif group_key not in group_keys:
                errors.append(SchemaError(f"{g_path}.group_key", f"references unknown group key '{group_key}'"))

            if not _is_non_empty_str(group.get("project_role")):
                errors.append(SchemaError(f"{g_path}.project_role", "must be a non-empty string"))

        for u_idx, user in enumerate(project.get("users_exceptions", [])):
            u_path = f"{base}.users_exceptions[{u_idx}]"
            if not (_is_non_empty_str(user.get("user_id")) or _is_non_empty_str(user.get("email"))):
                errors.append(SchemaError(f"{u_path}.user_id", "requires user_id or email"))
            if not _is_non_empty_str(user.get("role")):
                errors.append(SchemaError(f"{u_path}.role", "must be a non-empty string"))

        for rl_idx, rate_limit in enumerate(project.get("rate_limits", [])):
            rl_path = f"{base}.rate_limits[{rl_idx}]"
            if not _is_non_empty_str(rate_limit.get("model")):
                errors.append(SchemaError(f"{rl_path}.model", "must be a non-empty string"))

            any_set = False
            for key in (
                "max_requests_per_1_minute",
                "max_tokens_per_1_minute",
                "max_images_per_1_minute",
            ):
                if key in rate_limit and rate_limit[key] is not None:
                    any_set = True
                    if not isinstance(rate_limit[key], int) or rate_limit[key] < 0:
                        errors.append(SchemaError(f"{rl_path}.{key}", "must be a non-negative integer"))
            if not any_set:
                errors.append(SchemaError(rl_path, "at least one max_* value must be set"))

        _validate_string_list(
            values=project.get("project_api_keys_delete", []),
            path=f"{base}.project_api_keys_delete",
            errors=errors,
        )

    if errors:
        raise SchemaValidationError(errors)

    return normalized
