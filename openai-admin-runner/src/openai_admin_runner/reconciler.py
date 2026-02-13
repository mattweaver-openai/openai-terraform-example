from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from .api_client import APIError, OpenAIAdminClient
from .key_vault import KeyVaultWriter
from .report import ReconcileReport
from .schema import resolve_residency_prefix

logger = logging.getLogger(__name__)


@dataclass
class ReconcileOptions:
    allow_archive: bool = False
    prune: bool = False
    allow_admin_key_write: bool = False


class Reconciler:
    def __init__(
        self,
        *,
        client: OpenAIAdminClient,
        desired_state: dict[str, Any],
        options: ReconcileOptions,
        key_vault_writer: KeyVaultWriter | None = None,
    ):
        self.client = client
        self.desired_state = desired_state
        self.options = options
        self.key_vault_writer = key_vault_writer

        self.group_ids_by_key: dict[str, str] = {}
        self.group_keys_by_id: dict[str, str] = {}
        self.role_ids_by_key: dict[str, str] = {}
        self.project_ids_by_key: dict[str, str] = {}
        self.project_role_ids_by_key: dict[tuple[str, str], str] = {}
        self.managed_org_role_ids: set[str] = set()
        self.managed_project_role_ids_by_project: dict[str, set[str]] = {}
        self.users_by_email: dict[str, dict[str, Any]] = {}
        self.users_by_id: dict[str, dict[str, Any]] = {}

    def plan(self) -> dict[str, Any]:
        return self._run(apply=False)

    def apply(self) -> dict[str, Any]:
        return self._run(apply=True)

    def _run(self, *, apply: bool) -> dict[str, Any]:
        report = ReconcileReport(mode="apply" if apply else "plan")

        try:
            self._load_users(report)
            self._reconcile_org_roles(report, apply=apply)
            self._reconcile_org_groups(report, apply=apply)
            self._reconcile_org_group_memberships(report, apply=apply)
            self._reconcile_org_role_bindings(report, apply=apply)

            self._reconcile_projects(report, apply=apply)
            self._reconcile_project_roles(report, apply=apply)
            self._reconcile_project_memberships(report, apply=apply)
            self._reconcile_project_role_bindings(report, apply=apply)
            self._reconcile_service_accounts(report, apply=apply)
            self._reconcile_rate_limits(report, apply=apply)
            self._reconcile_project_api_key_deletions(report, apply=apply)
            self._capture_admin_api_key_inventory(report, apply=apply)
        except APIError as exc:
            report.add_error(str(exc))

        report.outputs["project_ids_by_key"] = dict(self.project_ids_by_key)
        report.outputs["service_account_ids_by_key"] = dict(report.outputs.get("service_account_ids_by_key", {}))
        return report.to_dict()

    def _load_users(self, report: ReconcileReport) -> None:
        users = self.client.list_users()
        for user in users:
            user_id = user.get("id")
            email = (user.get("email") or "").lower()
            if user_id:
                self.users_by_id[user_id] = user
            if email:
                self.users_by_email[email] = user
        report.add_action(
            resource_type="organization.users",
            action="noop",
            status="applied",
            message=f"Loaded {len(users)} organization users",
        )

    def _reconcile_org_roles(self, report: ReconcileReport, *, apply: bool) -> None:
        desired_roles = self.desired_state["organization"].get("roles", [])
        existing_roles = self.client.list_organization_roles()

        role_by_name = {
            r.get("name"): r for r in existing_roles if r.get("name") and r.get("resource_type") == "api.organization"
        }

        for role_cfg in desired_roles:
            key = role_cfg["key"]
            role_name = role_cfg["role_name"]
            expected_permissions = sorted(role_cfg.get("permissions", []))
            expected_description = role_cfg.get("description")

            existing = role_by_name.get(role_name)
            if not existing:
                report.add_action(
                    resource_type="organization.role",
                    action="create",
                    key=key,
                    message=f"Create organization role '{role_name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    created = self.client.create_organization_role(
                        {
                            "role_name": role_name,
                            "permissions": expected_permissions,
                            "description": expected_description,
                        }
                    )
                    created_role_id = created.get("id")
                    if created_role_id:
                        self.role_ids_by_key[key] = created_role_id
                        self.managed_org_role_ids.add(created_role_id)
                continue

            role_id = existing["id"]
            self.role_ids_by_key[key] = role_id
            self.managed_org_role_ids.add(role_id)

            current_permissions = sorted(existing.get("permissions") or [])
            current_description = existing.get("description")
            mutable = not existing.get("predefined_role", False)

            if mutable and (current_permissions != expected_permissions or current_description != expected_description):
                report.add_action(
                    resource_type="organization.role",
                    action="update",
                    key=key,
                    resource_id=role_id,
                    message=f"Update organization role '{role_name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.update_organization_role(
                        role_id,
                        {
                            "role_name": role_name,
                            "permissions": expected_permissions,
                            "description": expected_description,
                        },
                    )
            else:
                report.add_action(
                    resource_type="organization.role",
                    action="noop",
                    key=key,
                    resource_id=role_id,
                    message=f"Role '{role_name}' is in sync",
                    status="applied",
                )

    def _reconcile_org_groups(self, report: ReconcileReport, *, apply: bool) -> None:
        desired_groups = self.desired_state["organization"].get("groups", [])
        existing_groups = self.client.list_groups()
        existing_by_name = {g.get("name"): g for g in existing_groups if g.get("name")}
        existing_by_id = {g.get("id"): g for g in existing_groups if g.get("id")}
        existing_by_scim_external_id = {
            scim_external_id: g
            for g in existing_groups
            if (scim_external_id := self._extract_group_scim_external_id(g))
        }

        for group_cfg in desired_groups:
            key = group_cfg["key"]
            name = group_cfg["name"]
            existing_id = group_cfg.get("existing_id")
            scim_external_id = group_cfg.get("scim_external_id")
            existing = None

            if existing_id:
                existing = existing_by_id.get(existing_id)
                if not existing:
                    report.add_warning(
                        f"organization.groups '{key}' requested existing_id '{existing_id}' but no matching group was found; falling back to SCIM/name match"
                    )

            if not existing and scim_external_id:
                existing = existing_by_scim_external_id.get(scim_external_id)
                if not existing:
                    report.add_warning(
                        f"organization.groups '{key}' requested scim_external_id '{scim_external_id}' but no matching group was found; falling back to name match"
                    )

            if not existing:
                existing = existing_by_name.get(name)

            if not existing:
                report.add_action(
                    resource_type="organization.group",
                    action="create",
                    key=key,
                    message=f"Create group '{name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    created = self.client.create_group({"name": name})
                    created_group_id = created.get("id")
                    if created_group_id:
                        self.group_ids_by_key[key] = created_group_id
                        self.group_keys_by_id[created_group_id] = key
                continue

            group_id = existing["id"]
            self.group_ids_by_key[key] = group_id
            self.group_keys_by_id[group_id] = key

            existing_name = existing.get("name")
            is_scim_managed = bool(existing.get("is_scim_managed"))
            if existing_name != name:
                if is_scim_managed:
                    report.add_warning(
                        f"Group '{key}' name drift detected ('{existing_name}' != '{name}'), but group is SCIM-managed."
                    )
                else:
                    report.add_action(
                        resource_type="organization.group",
                        action="update",
                        key=key,
                        resource_id=group_id,
                        message=f"Rename group '{existing_name}' to '{name}'",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.update_group(group_id, {"name": name})

            else:
                report.add_action(
                    resource_type="organization.group",
                    action="noop",
                    key=key,
                    resource_id=group_id,
                    message=f"Group '{name}' is in sync",
                    status="applied",
                )

        if self.options.prune:
            desired_group_ids = {
                self.group_ids_by_key[g["key"]]
                for g in desired_groups
                if self.group_ids_by_key.get(g["key"])
            }
            for group in existing_groups:
                group_name = group.get("name")
                group_id = group.get("id")
                if not group_name or not group_id:
                    continue
                if group_id in desired_group_ids:
                    continue
                if group.get("is_scim_managed"):
                    continue
                report.add_action(
                    resource_type="organization.group",
                    action="delete",
                    resource_id=group_id,
                    message=f"Prune unmanaged group '{group_name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.delete_group(group_id)

    def _reconcile_org_group_memberships(self, report: ReconcileReport, *, apply: bool) -> None:
        desired_org_users = self.desired_state["organization"].get("users", [])
        if not desired_org_users:
            return

        users_strategy = self.desired_state["organization"].get("users_strategy", "additive")
        authoritative = self._is_authoritative(users_strategy)
        desired_by_group_id: dict[str, set[str]] = {}

        for assignment in desired_org_users:
            user_id = assignment.get("user_id")
            if not user_id and assignment.get("email"):
                user = self.users_by_email.get(assignment["email"].lower())
                user_id = user.get("id") if user else None

            group_key = assignment.get("group_key")
            if not user_id or not group_key:
                report.add_warning(f"Skipping organization.users entry with missing user_id/group_key: {assignment}")
                continue

            group_id = self.group_ids_by_key.get(group_key)
            if not group_id:
                report.add_warning(f"organization.users references unknown group_key '{group_key}'")
                continue

            desired_by_group_id.setdefault(group_id, set()).add(user_id)

        for group_id, desired_user_ids in desired_by_group_id.items():
            group_key = self.group_keys_by_id.get(group_id, group_id)
            existing_users = {u.get("id") for u in self.client.list_group_users(group_id) if u.get("id")}

            for user_id in sorted(desired_user_ids):
                if user_id in existing_users:
                    report.add_action(
                        resource_type="organization.group_user",
                        action="noop",
                        key=f"{group_key}:{user_id}",
                        resource_id=group_id,
                        message="Group user assignment in sync",
                        status="applied",
                    )
                    continue

                report.add_action(
                    resource_type="organization.group_user",
                    action="assign",
                    key=f"{group_key}:{user_id}",
                    resource_id=group_id,
                    message="Assign user to organization group",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.add_group_user(group_id, user_id)

            if not authoritative:
                continue

            removable_user_ids = existing_users - desired_user_ids
            for user_id in sorted(removable_user_ids):
                report.add_action(
                    resource_type="organization.group_user",
                    action="delete",
                    key=f"{group_key}:{user_id}",
                    resource_id=group_id,
                    message="Remove unmanaged user from organization group",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.remove_group_user(group_id, user_id)

    def _reconcile_org_role_bindings(self, report: ReconcileReport, *, apply: bool) -> None:
        desired_bindings = self.desired_state["organization"].get("role_bindings", [])
        strategy = self.desired_state["organization"].get("role_bindings_strategy", "additive")
        authoritative = self._is_authoritative(strategy)

        desired_group_roles_by_group_id: dict[str, set[str]] = {}
        desired_user_roles_by_user_id: dict[str, set[str]] = {}

        for binding in desired_bindings:
            role_key = binding["role_key"]
            role_id = self.role_ids_by_key.get(role_key)
            if not role_id:
                report.add_warning(f"Missing role id for binding {binding}")
                continue

            subject_type = binding["subject_type"]
            if subject_type == "group":
                subject_group_key = binding["subject_key"]
                group_id = self.group_ids_by_key.get(subject_group_key)
                if not group_id:
                    report.add_warning(f"Unknown group key in binding: {subject_group_key}")
                    continue

                desired_group_roles_by_group_id.setdefault(group_id, set()).add(role_id)
                continue

            subject_user = self._resolve_user_id(
                user_id=binding.get("subject_user_id"),
                email=binding.get("subject_email"),
            )
            if not subject_user:
                report.add_warning(f"Unable to resolve user for binding: {binding}")
                continue

            desired_user_roles_by_user_id.setdefault(subject_user, set()).add(role_id)

        for group_id, desired_role_ids in desired_group_roles_by_group_id.items():
            existing_role_ids = {
                existing_role_id
                for existing_role_id in (self._extract_role_id(r) for r in self.client.list_group_roles(group_id))
                if existing_role_id
            }
            subject_group_key = self.group_keys_by_id.get(group_id, group_id)

            for role_id in sorted(desired_role_ids):
                role_key = self._resolve_org_role_key(role_id)
                binding_key = f"{subject_group_key}:{role_key or role_id}"
                if role_id in existing_role_ids:
                    report.add_action(
                        resource_type="organization.group_role_binding",
                        action="noop",
                        key=binding_key,
                        resource_id=group_id,
                        message="Organization group role binding in sync",
                        status="applied",
                    )
                    continue

                report.add_action(
                    resource_type="organization.group_role_binding",
                    action="assign",
                    key=binding_key,
                    resource_id=group_id,
                    message="Assign organization role to group",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.assign_group_role(group_id, role_id)

            if not authoritative:
                continue

            removable_role_ids = (existing_role_ids - desired_role_ids) & self.managed_org_role_ids
            for role_id in sorted(removable_role_ids):
                role_key = self._resolve_org_role_key(role_id)
                binding_key = f"{subject_group_key}:{role_key or role_id}"
                report.add_action(
                    resource_type="organization.group_role_binding",
                    action="unassign",
                    key=binding_key,
                    resource_id=group_id,
                    message="Unassign unmanaged organization role from group",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.unassign_group_role(group_id, role_id)

        for user_id, desired_role_ids in desired_user_roles_by_user_id.items():
            existing_role_ids = {
                existing_role_id
                for existing_role_id in (self._extract_role_id(r) for r in self.client.list_user_roles(user_id))
                if existing_role_id
            }

            for role_id in sorted(desired_role_ids):
                role_key = self._resolve_org_role_key(role_id)
                binding_key = f"{user_id}:{role_key or role_id}"
                if role_id in existing_role_ids:
                    report.add_action(
                        resource_type="organization.user_role_binding",
                        action="noop",
                        key=binding_key,
                        resource_id=user_id,
                        message="Organization user role binding in sync",
                        status="applied",
                    )
                    continue

                report.add_action(
                    resource_type="organization.user_role_binding",
                    action="assign",
                    key=binding_key,
                    resource_id=user_id,
                    message="Assign organization role to user",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.assign_user_role(user_id, role_id)

            if not authoritative:
                continue

            removable_role_ids = (existing_role_ids - desired_role_ids) & self.managed_org_role_ids
            for role_id in sorted(removable_role_ids):
                role_key = self._resolve_org_role_key(role_id)
                binding_key = f"{user_id}:{role_key or role_id}"
                report.add_action(
                    resource_type="organization.user_role_binding",
                    action="unassign",
                    key=binding_key,
                    resource_id=user_id,
                    message="Unassign unmanaged organization role from user",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.unassign_user_role(user_id, role_id)

    def _reconcile_projects(self, report: ReconcileReport, *, apply: bool) -> None:
        org = self.desired_state["organization"]
        desired_projects = self.desired_state.get("projects", [])
        existing_projects = self.client.list_projects(include_archived=True)
        existing_by_name = {p.get("name"): p for p in existing_projects if p.get("name")}
        existing_by_id = {p.get("id"): p for p in existing_projects if p.get("id")}

        protected_projects = {p for p in org.get("protected_projects", []) if isinstance(p, str)}
        desired_project_ids: set[str] = set()

        for project_cfg in desired_projects:
            key = project_cfg["key"]
            name = project_cfg["name"]
            existing_id = project_cfg.get("existing_id")

            expected_prefix = resolve_residency_prefix(project_cfg.get("residency"), org["domain_prefix_default"])
            runtime_prefix = project_cfg.get("runtime_domain_prefix")
            if project_cfg.get("enforce_domain_prefix") and runtime_prefix != expected_prefix:
                report.add_warning(
                    f"Project '{name}' runtime_domain_prefix '{runtime_prefix}' does not match residency '{project_cfg.get('residency')}' expected '{expected_prefix}'"
                )

            report.outputs["project_runtime_base_urls"][key] = f"https://{runtime_prefix}/v1"

            existing = existing_by_id.get(existing_id) if existing_id else None
            if existing_id and not existing:
                report.add_warning(
                    f"Project '{key}' requested existing_id '{existing_id}' but no matching project was found; falling back to name match"
                )
            if not existing:
                existing = existing_by_name.get(name)
            if not existing:
                report.add_action(
                    resource_type="project",
                    action="create",
                    key=key,
                    message=f"Create project '{name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    created = self.client.create_project({"name": name})
                    created_project_id = created.get("id")
                    if created_project_id:
                        self.project_ids_by_key[key] = created_project_id
                        desired_project_ids.add(created_project_id)
                continue

            project_id = existing["id"]
            self.project_ids_by_key[key] = project_id
            desired_project_ids.add(project_id)
            if existing.get("status") == "archived":
                report.add_warning(f"Project '{name}' is archived; downstream write operations may fail")

            existing_name = existing.get("name")
            if existing_name != name:
                if existing.get("status") == "archived":
                    report.add_warning(f"Project '{key}' name drift detected but project is archived.")
                else:
                    report.add_action(
                        resource_type="project",
                        action="update",
                        key=key,
                        resource_id=project_id,
                        message=f"Rename project '{existing_name}' to '{name}'",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.modify_project(project_id, {"name": name})
            else:
                report.add_action(
                    resource_type="project",
                    action="noop",
                    key=key,
                    resource_id=project_id,
                    message=f"Project '{name}' is in sync",
                    status="applied",
                )

        if self.options.prune and self.options.allow_archive:
            for project in existing_projects:
                project_name = project.get("name")
                project_id = project.get("id")
                status = project.get("status")
                if not project_name or not project_id:
                    continue
                if status == "archived":
                    continue
                if project_id in desired_project_ids or project_name in protected_projects:
                    continue

                report.add_action(
                    resource_type="project",
                    action="archive",
                    key=project_name,
                    resource_id=project_id,
                    message=f"Archive unmanaged project '{project_name}'",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.archive_project(project_id)

    def _reconcile_project_roles(self, report: ReconcileReport, *, apply: bool) -> None:
        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            existing_roles = self.client.list_project_roles(project_id)
            roles_by_name = {r.get("name"): r for r in existing_roles if r.get("name")}
            desired_role_names = {r["role_name"] for r in project_cfg.get("roles", [])}
            managed_role_ids = self.managed_project_role_ids_by_project.setdefault(project_key, set())

            for role_cfg in project_cfg.get("roles", []):
                role_key = role_cfg["key"]
                role_name = role_cfg["role_name"]
                existing = roles_by_name.get(role_name)

                if not existing:
                    report.add_action(
                        resource_type="project.role",
                        action="create",
                        key=f"{project_key}:{role_key}",
                        resource_id=project_id,
                        message=f"Create project role '{role_name}'",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        created = self.client.create_project_role(
                            project_id,
                            {
                                "role_name": role_name,
                                "permissions": role_cfg.get("permissions", []),
                                "description": role_cfg.get("description"),
                            },
                        )
                        created_role_id = created.get("id")
                        if created_role_id:
                            self.project_role_ids_by_key[(project_key, role_key)] = created_role_id
                            managed_role_ids.add(created_role_id)
                    continue

                existing_role_id = existing["id"]
                self.project_role_ids_by_key[(project_key, role_key)] = existing_role_id
                managed_role_ids.add(existing_role_id)
                mutable = not existing.get("predefined_role", False)
                current_permissions = sorted(existing.get("permissions") or [])
                expected_permissions = sorted(role_cfg.get("permissions") or [])
                current_description = existing.get("description")
                expected_description = role_cfg.get("description")

                if mutable and (current_permissions != expected_permissions or current_description != expected_description):
                    report.add_action(
                        resource_type="project.role",
                        action="update",
                        key=f"{project_key}:{role_key}",
                        resource_id=existing["id"],
                        message=f"Update project role '{role_name}'",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.update_project_role(
                            project_id,
                            existing["id"],
                            {
                                "role_name": role_name,
                                "permissions": role_cfg.get("permissions", []),
                                "description": role_cfg.get("description"),
                            },
                        )
                else:
                    report.add_action(
                        resource_type="project.role",
                        action="noop",
                        key=f"{project_key}:{role_key}",
                        resource_id=existing["id"],
                        message=f"Project role '{role_name}' in sync",
                        status="applied",
                    )

            if self.options.prune:
                for existing_role in existing_roles:
                    existing_role_id = existing_role.get("id")
                    existing_role_name = existing_role.get("name")
                    if not existing_role_id or not existing_role_name:
                        continue
                    if existing_role.get("predefined_role"):
                        continue
                    if existing_role_name in desired_role_names:
                        continue

                    report.add_action(
                        resource_type="project.role",
                        action="delete",
                        key=f"{project_key}:{existing_role_name}",
                        resource_id=existing_role_id,
                        message=f"Prune unmanaged project role '{existing_role_name}'",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.delete_project_role(project_id, existing_role_id)

    def _reconcile_project_memberships(self, report: ReconcileReport, *, apply: bool) -> None:
        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            desired_groups = project_cfg.get("groups", [])
            existing_groups = self.client.list_project_groups(project_id)
            existing_groups_by_id = {
                group_id: g for g in existing_groups if (group_id := self._extract_group_id(g))
            }
            desired_group_ids: set[str] = set()
            groups_authoritative = self._is_authoritative(project_cfg.get("groups_strategy", "additive"))

            for group_cfg in desired_groups:
                group_key = group_cfg["group_key"]
                group_id = self.group_ids_by_key.get(group_key)
                if not group_id:
                    report.add_warning(f"Project '{project_key}' references unknown group key '{group_key}'")
                    continue

                desired_group_ids.add(group_id)

                existing = existing_groups_by_id.get(group_id)
                if existing:
                    desired_project_role = group_cfg.get("project_role")
                    existing_project_role = self._extract_project_membership_role(existing)
                    role_changed = (
                        desired_project_role is not None
                        and existing_project_role is not None
                        and desired_project_role != existing_project_role
                    )

                    if role_changed:
                        report.add_action(
                            resource_type="project.group_membership",
                            action="update",
                            key=f"{project_key}:{group_key}",
                            resource_id=project_id,
                            message="Update project group membership role",
                            details={"from": existing_project_role, "to": desired_project_role},
                            status="planned" if not apply else "applied",
                        )
                        if apply:
                            self.client.remove_project_group(project_id, group_id)
                            self.client.add_project_group(
                                project_id,
                                {
                                    "group_id": group_id,
                                    "role": desired_project_role,
                                },
                            )
                    else:
                        report.add_action(
                            resource_type="project.group_membership",
                            action="noop",
                            key=f"{project_key}:{group_key}",
                            resource_id=project_id,
                            message="Project group membership in sync",
                            status="applied",
                        )
                    continue

                report.add_action(
                    resource_type="project.group_membership",
                    action="assign",
                    key=f"{project_key}:{group_key}",
                    resource_id=project_id,
                    message="Add group to project",
                    details={"role": group_cfg.get("project_role")},
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.add_project_group(
                        project_id,
                        {
                            "group_id": group_id,
                            "role": group_cfg.get("project_role"),
                        },
                    )

            if self.options.prune or groups_authoritative:
                for group_id, group_payload in existing_groups_by_id.items():
                    if group_id in desired_group_ids:
                        continue
                    group_name = self._extract_group_name(group_payload)
                    report.add_action(
                        resource_type="project.group_membership",
                        action="delete",
                        key=f"{project_key}:{group_name or group_id}",
                        resource_id=project_id,
                        message="Remove unmanaged group from project",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.remove_project_group(project_id, group_id)

            users_exceptions_strategy = project_cfg.get("users_exceptions_strategy", "additive")
            users_exceptions_authoritative = self._is_authoritative(users_exceptions_strategy)
            existing_users = {}
            for user in self.client.list_project_users(project_id):
                user_id = self._extract_user_id(user)
                if user_id:
                    existing_users[user_id] = user

            desired_user_ids: set[str] = set()
            for user_cfg in project_cfg.get("users_exceptions", []):
                user_id = self._resolve_user_id(user_cfg.get("user_id"), user_cfg.get("email"))
                if not user_id:
                    report.add_warning(f"Could not resolve project user exception {user_cfg}")
                    continue

                desired_user_ids.add(user_id)
                desired_role = user_cfg.get("role")
                current = existing_users.get(user_id)
                if not current:
                    report.add_action(
                        resource_type="project.user_exception",
                        action="assign",
                        key=f"{project_key}:{user_id}",
                        resource_id=project_id,
                        message="Add project user exception",
                        details={"role": desired_role},
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.add_project_user(project_id, {"user_id": user_id, "role": desired_role})
                    continue

                if current.get("role") != desired_role:
                    report.add_action(
                        resource_type="project.user_exception",
                        action="update",
                        key=f"{project_key}:{user_id}",
                        resource_id=project_id,
                        message="Update project user exception role",
                        details={"from": current.get("role"), "to": desired_role},
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.modify_project_user(project_id, user_id, {"role": desired_role})
                else:
                    report.add_action(
                        resource_type="project.user_exception",
                        action="noop",
                        key=f"{project_key}:{user_id}",
                        resource_id=project_id,
                        message="Project user exception in sync",
                        status="applied",
                    )

            if self.options.prune or users_exceptions_authoritative:
                removable_user_ids = set(existing_users) - desired_user_ids
                for user_id in sorted(removable_user_ids):
                    report.add_action(
                        resource_type="project.user_exception",
                        action="delete",
                        key=f"{project_key}:{user_id}",
                        resource_id=project_id,
                        message="Remove unmanaged project user exception",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.delete_project_user(project_id, user_id)

    def _reconcile_project_role_bindings(self, report: ReconcileReport, *, apply: bool) -> None:
        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            bindings = project_cfg.get("role_bindings", [])
            strategy = project_cfg.get("role_bindings_strategy", "additive")
            authoritative = self._is_authoritative(strategy)
            managed_project_role_ids = self.managed_project_role_ids_by_project.get(project_key, set())

            desired_group_role_ids_by_group_id: dict[str, set[str]] = {}
            desired_user_role_ids_by_user_id: dict[str, set[str]] = {}

            for binding in bindings:
                role_key = binding["role_key"]
                role_id = self.project_role_ids_by_key.get((project_key, role_key))
                if not role_id:
                    report.add_warning(f"Project '{project_key}' missing role id for {role_key}")
                    continue

                subject_type = binding["subject_type"]
                if subject_type == "group":
                    group_id = self.group_ids_by_key.get(binding.get("subject_key"))
                    if not group_id:
                        report.add_warning(f"Unknown group key in project binding: {binding}")
                        continue
                    desired_group_role_ids_by_group_id.setdefault(group_id, set()).add(role_id)
                    continue

                user_id = self._resolve_user_id(binding.get("subject_user_id"), binding.get("subject_email"))
                if not user_id:
                    report.add_warning(f"Unable to resolve user in project binding: {binding}")
                    continue
                desired_user_role_ids_by_user_id.setdefault(user_id, set()).add(role_id)

            for group_id, desired_role_ids in desired_group_role_ids_by_group_id.items():
                existing_role_ids = {
                    role_id
                    for role_id in (
                        self._extract_role_id(r) for r in self.client.list_project_group_role_assignments(project_id, group_id)
                    )
                    if role_id
                }
                subject_group_key = self.group_keys_by_id.get(group_id, group_id)
                for role_id in sorted(desired_role_ids):
                    role_key = self._resolve_project_role_key(project_key, role_id)
                    binding_key = f"{project_key}:{subject_group_key}:{role_key or role_id}"
                    if role_id in existing_role_ids:
                        report.add_action(
                            resource_type="project.group_role_binding",
                            action="noop",
                            key=binding_key,
                            resource_id=project_id,
                            message="Project group role binding in sync",
                            status="applied",
                        )
                        continue

                    report.add_action(
                        resource_type="project.group_role_binding",
                        action="assign",
                        key=binding_key,
                        resource_id=project_id,
                        message="Assign project role to group",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.assign_project_group_role(project_id, group_id, role_id)

                if not authoritative:
                    continue

                removable_role_ids = (existing_role_ids - desired_role_ids) & managed_project_role_ids
                for role_id in sorted(removable_role_ids):
                    role_key = self._resolve_project_role_key(project_key, role_id)
                    binding_key = f"{project_key}:{subject_group_key}:{role_key or role_id}"
                    report.add_action(
                        resource_type="project.group_role_binding",
                        action="unassign",
                        key=binding_key,
                        resource_id=project_id,
                        message="Unassign unmanaged project role from group",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.unassign_project_group_role(project_id, group_id, role_id)

            for user_id, desired_role_ids in desired_user_role_ids_by_user_id.items():
                existing_role_ids = {
                    role_id
                    for role_id in (
                        self._extract_role_id(r) for r in self.client.list_project_user_role_assignments(project_id, user_id)
                    )
                    if role_id
                }
                for role_id in sorted(desired_role_ids):
                    role_key = self._resolve_project_role_key(project_key, role_id)
                    binding_key = f"{project_key}:{user_id}:{role_key or role_id}"
                    if role_id in existing_role_ids:
                        report.add_action(
                            resource_type="project.user_role_binding",
                            action="noop",
                            key=binding_key,
                            resource_id=project_id,
                            message="Project user role binding in sync",
                            status="applied",
                        )
                        continue

                    report.add_action(
                        resource_type="project.user_role_binding",
                        action="assign",
                        key=binding_key,
                        resource_id=project_id,
                        message="Assign project role to user",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.assign_project_user_role(project_id, user_id, role_id)

                if not authoritative:
                    continue

                removable_role_ids = (existing_role_ids - desired_role_ids) & managed_project_role_ids
                for role_id in sorted(removable_role_ids):
                    role_key = self._resolve_project_role_key(project_key, role_id)
                    binding_key = f"{project_key}:{user_id}:{role_key or role_id}"
                    report.add_action(
                        resource_type="project.user_role_binding",
                        action="unassign",
                        key=binding_key,
                        resource_id=project_id,
                        message="Unassign unmanaged project role from user",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.unassign_project_user_role(project_id, user_id, role_id)

    def _reconcile_service_accounts(self, report: ReconcileReport, *, apply: bool) -> None:
        service_account_ids = report.outputs.setdefault("service_account_ids_by_key", {})
        secret_names = report.outputs.setdefault("key_vault_secret_names", [])

        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            existing_service_accounts = self.client.list_project_service_accounts(project_id)
            existing_by_name = {sa.get("name"): sa for sa in existing_service_accounts if sa.get("name")}

            for sa_cfg in project_cfg.get("service_accounts", []):
                sa_key = sa_cfg["key"]
                sa_name = sa_cfg["name"]
                composite_key = f"{project_key}:{sa_key}"
                existing = existing_by_name.get(sa_name)

                if existing:
                    service_account_ids[composite_key] = existing["id"]
                    report.add_action(
                        resource_type="project.service_account",
                        action="noop",
                        key=composite_key,
                        resource_id=existing["id"],
                        message="Service account in sync",
                        status="applied",
                    )
                    if sa_cfg.get("rotate"):
                        report.add_warning(
                            f"rotate=true requested for '{composite_key}', but API does not support key rotation without replacement."
                        )
                    continue

                report.add_action(
                    resource_type="project.service_account",
                    action="create",
                    key=composite_key,
                    resource_id=project_id,
                    message="Create service account",
                    status="planned" if not apply else "applied",
                )

                if not apply:
                    continue

                if not self.key_vault_writer:
                    report.add_error(
                        f"Cannot create service account '{composite_key}' without Key Vault writer; refusing to create because key material is one-time."
                    )
                    continue

                created = self.client.create_project_service_account(project_id, {"name": sa_name})
                sa_id = created.get("id")
                if sa_id:
                    service_account_ids[composite_key] = sa_id

                api_key_value = (created.get("api_key") or {}).get("value")
                secret_name = sa_cfg.get("key_vault_secret_name")
                if secret_name and secret_name not in secret_names:
                    secret_names.append(secret_name)

                if not api_key_value:
                    report.add_warning(f"No one-time service account key returned for '{composite_key}'")
                    continue

                self.key_vault_writer.write_secret(secret_name=secret_name, secret_value=api_key_value)
                report.add_action(
                    resource_type="project.service_account_key",
                    action="create",
                    key=composite_key,
                    resource_id=sa_id,
                    message=f"Stored one-time service account key in Key Vault secret '{secret_name}'",
                    status="applied",
                )

            if self.options.prune:
                desired_names = {sa["name"] for sa in project_cfg.get("service_accounts", [])}
                for service_account in existing_service_accounts:
                    name = service_account.get("name")
                    service_account_id = service_account.get("id")
                    if not name or not service_account_id or name in desired_names:
                        continue
                    report.add_action(
                        resource_type="project.service_account",
                        action="delete",
                        key=f"{project_key}:{name}",
                        resource_id=service_account_id,
                        message="Prune unmanaged service account",
                        status="planned" if not apply else "applied",
                    )
                    if apply:
                        self.client.delete_project_service_account(project_id, service_account_id)

    def _reconcile_rate_limits(self, report: ReconcileReport, *, apply: bool) -> None:
        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            desired_rate_limits = project_cfg.get("rate_limits", [])
            if not desired_rate_limits:
                continue

            existing_limits = self.client.list_project_rate_limits(project_id)
            existing_by_model = {
                model: rl for rl in existing_limits if (model := self._extract_model_name(rl))
            }

            for limit_cfg in desired_rate_limits:
                model = limit_cfg["model"]
                existing = existing_by_model.get(model)
                if not existing:
                    report.add_warning(
                        f"Project '{project_key}' has no existing rate limit entry for model '{model}'. No create endpoint available."
                    )
                    continue

                update_payload: dict[str, int] = {}
                for field in (
                    "max_requests_per_1_minute",
                    "max_tokens_per_1_minute",
                    "max_images_per_1_minute",
                ):
                    desired_value = limit_cfg.get(field)
                    if desired_value is None:
                        continue
                    if existing.get(field) != desired_value:
                        update_payload[field] = desired_value

                if not update_payload:
                    report.add_action(
                        resource_type="project.rate_limit",
                        action="noop",
                        key=f"{project_key}:{model}",
                        resource_id=existing.get("id"),
                        message="Project rate limit in sync",
                        status="applied",
                    )
                    continue

                rate_limit_id = existing.get("id")
                report.add_action(
                    resource_type="project.rate_limit",
                    action="update",
                    key=f"{project_key}:{model}",
                    resource_id=rate_limit_id,
                    message="Update project rate limit",
                    details=update_payload,
                    status="planned" if not apply else "applied",
                )
                if apply and rate_limit_id:
                    self.client.update_project_rate_limit(project_id, rate_limit_id, update_payload)

    def _reconcile_project_api_key_deletions(self, report: ReconcileReport, *, apply: bool) -> None:
        for project_cfg in self.desired_state.get("projects", []):
            project_key = project_cfg["key"]
            project_id = self.project_ids_by_key.get(project_key)
            if not project_id:
                continue

            for key_id in project_cfg.get("project_api_keys_delete", []):
                report.add_action(
                    resource_type="project.api_key",
                    action="delete",
                    key=f"{project_key}:{key_id}",
                    resource_id=project_id,
                    message="Delete project API key",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    self.client.delete_project_api_key(project_id, key_id)

    def _capture_admin_api_key_inventory(self, report: ReconcileReport, *, apply: bool) -> None:
        keys = self.client.list_admin_api_keys()
        secret_names = report.outputs.setdefault("key_vault_secret_names", [])
        report.add_action(
            resource_type="organization.admin_api_keys",
            action="noop",
            status="applied",
            message=f"Inventory contains {len(keys)} admin API keys",
        )

        desired_ops = self.desired_state["organization"].get("admin_api_keys", [])
        if not desired_ops:
            return

        if not self.options.allow_admin_key_write:
            report.add_warning(
                "organization.admin_api_keys operations were requested but allow_admin_key_write=false; skipping mutations"
            )
            return

        by_name = {k.get("name"): k for k in keys if k.get("name")}
        by_id = {k.get("id"): k for k in keys if k.get("id")}

        for operation in desired_ops:
            op = operation.get("op")
            name = operation.get("name")
            key_id = operation.get("id")

            if op == "create" and name and name not in by_name:
                secret_name = operation.get("key_vault_secret_name")
                report.add_action(
                    resource_type="organization.admin_api_key",
                    action="create",
                    key=name,
                    message="Create admin API key",
                    status="planned" if not apply else "applied",
                )
                if apply:
                    if not self.key_vault_writer:
                        report.add_error(
                            f"Cannot create admin API key '{name}' without Key Vault writer; refusing to create because key material is one-time."
                        )
                        continue
                    if not secret_name:
                        report.add_error(
                            f"Cannot create admin API key '{name}' without key_vault_secret_name in desired state."
                        )
                        continue
                    created = self.client.create_admin_api_key(name)
                    key_value = created.get("value") or (created.get("api_key") or {}).get("value")
                    if not key_value:
                        report.add_warning(f"No one-time admin API key value returned for '{name}'")
                        continue
                    self.key_vault_writer.write_secret(secret_name=secret_name, secret_value=key_value)
                    if secret_name not in secret_names:
                        secret_names.append(secret_name)
                    report.add_action(
                        resource_type="organization.admin_api_key_secret",
                        action="create",
                        key=name,
                        message=f"Stored one-time admin API key in Key Vault secret '{secret_name}'",
                        status="applied",
                    )
            elif op == "delete":
                target_id = key_id
                if not target_id and name and name in by_name:
                    target_id = by_name[name].get("id")
                if not target_id:
                    report.add_warning(f"Admin API key delete operation could not find target: {operation}")
                    continue
                report.add_action(
                    resource_type="organization.admin_api_key",
                    action="delete",
                    key=target_id,
                    resource_id=target_id,
                    message="Delete admin API key",
                    status="planned" if not apply else "applied",
                )
                if apply and target_id in by_id:
                    self.client.delete_admin_api_key(target_id)

    def _resolve_user_id(self, user_id: str | None = None, email: str | None = None) -> str | None:
        if user_id:
            return user_id
        if email:
            user = self.users_by_email.get(email.lower())
            if user:
                return user.get("id")
        return None

    @staticmethod
    def _is_authoritative(strategy: str | None) -> bool:
        return (strategy or "").strip().lower() == "authoritative"

    def _resolve_org_role_key(self, role_id: str) -> str | None:
        for key, mapped_role_id in self.role_ids_by_key.items():
            if mapped_role_id == role_id:
                return key
        return None

    def _resolve_project_role_key(self, project_key: str, role_id: str) -> str | None:
        for (mapped_project_key, role_key), mapped_role_id in self.project_role_ids_by_key.items():
            if mapped_project_key == project_key and mapped_role_id == role_id:
                return role_key
        return None

    @staticmethod
    def _extract_group_id(payload: dict[str, Any]) -> str | None:
        return payload.get("group_id") or payload.get("id") or (payload.get("group") or {}).get("id")

    @staticmethod
    def _extract_group_name(payload: dict[str, Any]) -> str | None:
        return payload.get("group_name") or payload.get("name") or (payload.get("group") or {}).get("name")

    @staticmethod
    def _extract_group_scim_external_id(payload: dict[str, Any]) -> str | None:
        return (
            payload.get("scim_external_id")
            or payload.get("external_id")
            or (payload.get("group") or {}).get("scim_external_id")
            or (payload.get("group") or {}).get("external_id")
        )

    @staticmethod
    def _extract_user_id(payload: dict[str, Any]) -> str | None:
        return payload.get("id") or payload.get("user_id") or (payload.get("user") or {}).get("id")

    @staticmethod
    def _extract_role_id(payload: dict[str, Any]) -> str | None:
        return payload.get("id") or payload.get("role_id") or (payload.get("role") or {}).get("id")

    @staticmethod
    def _extract_model_name(payload: dict[str, Any]) -> str | None:
        model = payload.get("model")
        if isinstance(model, str):
            return model
        if isinstance(model, dict):
            return model.get("id") or model.get("name")
        return None

    @staticmethod
    def _extract_project_membership_role(payload: dict[str, Any]) -> str | None:
        return payload.get("role") or (payload.get("group") or {}).get("role")
