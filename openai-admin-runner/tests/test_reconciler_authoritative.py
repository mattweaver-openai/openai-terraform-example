from __future__ import annotations

import unittest
from typing import Any

from openai_admin_runner.reconciler import ReconcileOptions, Reconciler


class StrategyTestClient:
    def __init__(
        self,
        *,
        users: list[dict[str, Any]] | None = None,
        organization_roles: list[dict[str, Any]] | None = None,
        groups: list[dict[str, Any]] | None = None,
        group_users_by_group_id: dict[str, list[dict[str, Any]]] | None = None,
        group_roles_by_group_id: dict[str, list[dict[str, Any]]] | None = None,
        projects: list[dict[str, Any]] | None = None,
        project_roles_by_project_id: dict[str, list[dict[str, Any]]] | None = None,
        project_groups_by_project_id: dict[str, list[dict[str, Any]]] | None = None,
        project_users_by_project_id: dict[str, list[dict[str, Any]]] | None = None,
        project_group_role_assignments: dict[tuple[str, str], list[dict[str, Any]]] | None = None,
        project_user_role_assignments: dict[tuple[str, str], list[dict[str, Any]]] | None = None,
    ):
        self.users = users or []
        self.organization_roles = organization_roles or []
        self.groups = groups or []
        self.group_users_by_group_id = group_users_by_group_id or {}
        self.group_roles_by_group_id = group_roles_by_group_id or {}
        self.projects = projects or [{"id": "proj_1", "name": "Project One", "status": "active"}]
        self.project_roles_by_project_id = project_roles_by_project_id or {}
        self.project_groups_by_project_id = project_groups_by_project_id or {}
        self.project_users_by_project_id = project_users_by_project_id or {}
        self.project_group_role_assignments = project_group_role_assignments or {}
        self.project_user_role_assignments = project_user_role_assignments or {}

        self.created_groups: list[dict[str, Any]] = []
        self.updated_groups: list[tuple[str, dict[str, Any]]] = []
        self.removed_group_users: list[tuple[str, str]] = []
        self.unassigned_group_roles: list[tuple[str, str]] = []
        self.modified_projects: list[tuple[str, dict[str, Any]]] = []
        self.added_project_groups: list[tuple[str, dict[str, Any]]] = []
        self.removed_project_groups: list[tuple[str, str]] = []
        self.deleted_project_users: list[tuple[str, str]] = []
        self.unassigned_project_group_roles: list[tuple[str, str, str]] = []
        self.unassigned_project_user_roles: list[tuple[str, str, str]] = []

    def list_users(self) -> list[dict[str, Any]]:
        return list(self.users)

    def list_organization_roles(self) -> list[dict[str, Any]]:
        return list(self.organization_roles)

    def create_organization_role(self, payload: dict[str, Any]) -> dict[str, Any]:
        role_id = f"role_{len(self.organization_roles) + 1}"
        role = {"id": role_id, "name": payload["role_name"], "permissions": payload.get("permissions", [])}
        self.organization_roles.append({"resource_type": "api.organization", **role})
        return role

    def update_organization_role(self, role_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"id": role_id, **payload}

    def list_groups(self) -> list[dict[str, Any]]:
        return list(self.groups)

    def create_group(self, payload: dict[str, Any]) -> dict[str, Any]:
        created = {"id": f"group_{len(self.groups) + 1}", "name": payload["name"]}
        self.created_groups.append(created)
        self.groups.append(created)
        return created

    def update_group(self, group_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.updated_groups.append((group_id, payload))
        return {"id": group_id, **payload}

    def delete_group(self, group_id: str) -> dict[str, Any]:
        return {"id": group_id}

    def list_group_users(self, group_id: str) -> list[dict[str, Any]]:
        return list(self.group_users_by_group_id.get(group_id, []))

    def add_group_user(self, group_id: str, user_id: str) -> dict[str, Any]:
        self.group_users_by_group_id.setdefault(group_id, []).append({"id": user_id})
        return {"group_id": group_id, "user_id": user_id}

    def remove_group_user(self, group_id: str, user_id: str) -> dict[str, Any]:
        self.removed_group_users.append((group_id, user_id))
        return {"group_id": group_id, "user_id": user_id}

    def list_group_roles(self, group_id: str) -> list[dict[str, Any]]:
        return list(self.group_roles_by_group_id.get(group_id, []))

    def assign_group_role(self, group_id: str, role_id: str) -> dict[str, Any]:
        self.group_roles_by_group_id.setdefault(group_id, []).append({"id": role_id})
        return {"group_id": group_id, "role_id": role_id}

    def unassign_group_role(self, group_id: str, role_id: str) -> dict[str, Any]:
        self.unassigned_group_roles.append((group_id, role_id))
        return {"group_id": group_id, "role_id": role_id}

    def list_user_roles(self, user_id: str) -> list[dict[str, Any]]:
        _ = user_id
        return []

    def assign_user_role(self, user_id: str, role_id: str) -> dict[str, Any]:
        return {"user_id": user_id, "role_id": role_id}

    def unassign_user_role(self, user_id: str, role_id: str) -> dict[str, Any]:
        return {"user_id": user_id, "role_id": role_id}

    def list_projects(self, include_archived: bool = True) -> list[dict[str, Any]]:
        _ = include_archived
        return list(self.projects)

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        created = {"id": f"proj_{len(self.projects) + 1}", "name": payload["name"], "status": "active"}
        self.projects.append(created)
        return created

    def modify_project(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.modified_projects.append((project_id, payload))
        return {"id": project_id, **payload}

    def archive_project(self, project_id: str) -> dict[str, Any]:
        return {"id": project_id}

    def list_project_roles(self, project_id: str) -> list[dict[str, Any]]:
        return list(self.project_roles_by_project_id.get(project_id, []))

    def create_project_role(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        created = {
            "id": f"project_role_{project_id}_{len(self.project_roles_by_project_id.get(project_id, [])) + 1}",
            "name": payload["role_name"],
            "permissions": payload.get("permissions", []),
            "description": payload.get("description"),
        }
        self.project_roles_by_project_id.setdefault(project_id, []).append(created)
        return created

    def update_project_role(self, project_id: str, role_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"id": role_id, "project_id": project_id, **payload}

    def delete_project_role(self, project_id: str, role_id: str) -> dict[str, Any]:
        return {"id": role_id, "project_id": project_id}

    def list_project_groups(self, project_id: str) -> list[dict[str, Any]]:
        return list(self.project_groups_by_project_id.get(project_id, []))

    def add_project_group(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.added_project_groups.append((project_id, payload))
        return {"project_id": project_id, **payload}

    def remove_project_group(self, project_id: str, group_id: str) -> dict[str, Any]:
        self.removed_project_groups.append((project_id, group_id))
        return {"project_id": project_id, "group_id": group_id}

    def list_project_users(self, project_id: str) -> list[dict[str, Any]]:
        return list(self.project_users_by_project_id.get(project_id, []))

    def add_project_user(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"project_id": project_id, **payload}

    def modify_project_user(self, project_id: str, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"project_id": project_id, "user_id": user_id, **payload}

    def delete_project_user(self, project_id: str, user_id: str) -> dict[str, Any]:
        self.deleted_project_users.append((project_id, user_id))
        return {"project_id": project_id, "user_id": user_id}

    def list_project_group_role_assignments(self, project_id: str, group_id: str) -> list[dict[str, Any]]:
        return list(self.project_group_role_assignments.get((project_id, group_id), []))

    def assign_project_group_role(self, project_id: str, group_id: str, role_id: str) -> dict[str, Any]:
        return {"project_id": project_id, "group_id": group_id, "role_id": role_id}

    def unassign_project_group_role(self, project_id: str, group_id: str, role_id: str) -> dict[str, Any]:
        self.unassigned_project_group_roles.append((project_id, group_id, role_id))
        return {"project_id": project_id, "group_id": group_id, "role_id": role_id}

    def list_project_user_role_assignments(self, project_id: str, user_id: str) -> list[dict[str, Any]]:
        return list(self.project_user_role_assignments.get((project_id, user_id), []))

    def assign_project_user_role(self, project_id: str, user_id: str, role_id: str) -> dict[str, Any]:
        return {"project_id": project_id, "user_id": user_id, "role_id": role_id}

    def unassign_project_user_role(self, project_id: str, user_id: str, role_id: str) -> dict[str, Any]:
        self.unassigned_project_user_roles.append((project_id, user_id, role_id))
        return {"project_id": project_id, "user_id": user_id, "role_id": role_id}

    def list_project_service_accounts(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def create_project_service_account(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        _ = payload
        return {"id": f"sa_{project_id}", "name": "sa", "api_key": {"value": "sk-test"}}

    def delete_project_service_account(self, project_id: str, service_account_id: str) -> dict[str, Any]:
        return {"project_id": project_id, "id": service_account_id}

    def list_project_rate_limits(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def list_admin_api_keys(self) -> list[dict[str, Any]]:
        return []

    def delete_project_api_key(self, project_id: str, key_id: str) -> dict[str, Any]:
        return {"project_id": project_id, "key_id": key_id}


class ReconcilerAuthoritativeTests(unittest.TestCase):
    def _desired_state(self) -> dict[str, Any]:
        return {
            "schema_version": "v1",
            "organization": {
                "residency_default": "eu",
                "domain_prefix_default": "eu.api.openai.com",
                "groups": [{"key": "support_team", "name": "Support Team", "scim_external_id": "aad-support"}],
                "users_strategy": "additive",
                "users": [],
                "roles": [],
                "role_bindings_strategy": "additive",
                "role_bindings": [],
                "protected_projects": [],
                "admin_api_keys": [],
            },
            "projects": [
                {
                    "key": "project_one",
                    "name": "Project One",
                    "residency": "eu",
                    "runtime_domain_prefix": "eu.api.openai.com",
                    "enforce_domain_prefix": True,
                    "groups_strategy": "additive",
                    "groups": [],
                    "users_exceptions_strategy": "additive",
                    "users_exceptions": [],
                    "roles": [],
                    "role_bindings_strategy": "additive",
                    "role_bindings": [],
                    "service_accounts": [],
                    "rate_limits": [],
                    "project_api_keys_delete": [],
                }
            ],
        }

    def _run_apply(self, desired_state: dict[str, Any], client: StrategyTestClient) -> dict[str, Any]:
        reconciler = Reconciler(
            client=client,
            desired_state=desired_state,
            options=ReconcileOptions(allow_archive=False, prune=False),
            key_vault_writer=None,
        )
        return reconciler.apply()

    def test_authoritative_org_users_removes_unmanaged_group_members(self) -> None:
        desired_state = self._desired_state()
        desired_state["organization"]["users_strategy"] = "authoritative"
        desired_state["organization"]["users"] = [{"user_id": "user_1", "group_key": "support_team"}]

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            group_users_by_group_id={"grp_1": [{"id": "user_1"}, {"id": "user_2"}]},
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.removed_group_users, [("grp_1", "user_2")])

    def test_authoritative_org_role_bindings_unassigns_extra_managed_roles(self) -> None:
        desired_state = self._desired_state()
        desired_state["organization"]["role_bindings_strategy"] = "authoritative"
        desired_state["organization"]["roles"] = [
            {
                "key": "role_a",
                "scope": "organization",
                "role_name": "Role A",
                "permissions": ["api.groups.read"],
            },
            {
                "key": "role_b",
                "scope": "organization",
                "role_name": "Role B",
                "permissions": ["api.groups.write"],
            },
        ]
        desired_state["organization"]["role_bindings"] = [
            {"subject_type": "group", "subject_key": "support_team", "role_key": "role_a"}
        ]

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            organization_roles=[
                {"id": "org_role_a", "name": "Role A", "resource_type": "api.organization"},
                {"id": "org_role_b", "name": "Role B", "resource_type": "api.organization"},
            ],
            group_roles_by_group_id={"grp_1": [{"id": "org_role_a"}, {"id": "org_role_b"}]},
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.unassigned_group_roles, [("grp_1", "org_role_b")])

    def test_authoritative_project_user_exceptions_deletes_unmanaged_users(self) -> None:
        desired_state = self._desired_state()
        desired_state["projects"][0]["users_exceptions_strategy"] = "authoritative"
        desired_state["projects"][0]["users_exceptions"] = [{"user_id": "user_1", "role": "member"}]

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            project_users_by_project_id={
                "proj_1": [{"id": "user_1", "role": "member"}, {"id": "user_2", "role": "viewer"}]
            },
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.deleted_project_users, [("proj_1", "user_2")])

    def test_authoritative_project_role_bindings_unassigns_extra_roles(self) -> None:
        desired_state = self._desired_state()
        desired_state["projects"][0]["roles"] = [
            {
                "key": "proj_role_a",
                "scope": "project",
                "role_name": "Project Role A",
                "permissions": ["api.project.read"],
            },
            {
                "key": "proj_role_b",
                "scope": "project",
                "role_name": "Project Role B",
                "permissions": ["api.project.write"],
            },
        ]
        desired_state["projects"][0]["role_bindings_strategy"] = "authoritative"
        desired_state["projects"][0]["role_bindings"] = [
            {"subject_type": "group", "subject_key": "support_team", "role_key": "proj_role_a"}
        ]

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            project_roles_by_project_id={
                "proj_1": [
                    {
                        "id": "proj_role_a_id",
                        "name": "Project Role A",
                        "permissions": ["api.project.read"],
                    },
                    {
                        "id": "proj_role_b_id",
                        "name": "Project Role B",
                        "permissions": ["api.project.write"],
                    },
                ]
            },
            project_group_role_assignments={("proj_1", "grp_1"): [{"id": "proj_role_a_id"}, {"id": "proj_role_b_id"}]},
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.unassigned_project_group_roles, [("proj_1", "grp_1", "proj_role_b_id")])

    def test_scim_group_matching_uses_external_id_before_name(self) -> None:
        desired_state = self._desired_state()
        desired_state["organization"]["groups"] = [
            {
                "key": "support_team",
                "name": "Support Team Desired",
                "scim_external_id": "aad-support",
            }
        ]

        client = StrategyTestClient(
            groups=[
                {
                    "id": "grp_1",
                    "name": "Legacy SCIM Name",
                    "scim_external_id": "aad-support",
                    "is_scim_managed": True,
                }
            ]
        )

        report = self._run_apply(desired_state, client)
        create_actions = [
            action
            for action in report["actions"]
            if action["resource_type"] == "organization.group" and action["action"] == "create"
        ]
        self.assertEqual(create_actions, [])
        self.assertEqual(client.created_groups, [])

    def test_project_existing_id_allows_stable_matching_and_rename(self) -> None:
        desired_state = self._desired_state()
        desired_state["projects"][0]["existing_id"] = "proj_legacy"

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            projects=[{"id": "proj_legacy", "name": "Legacy Name", "status": "active"}],
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.modified_projects, [("proj_legacy", {"name": "Project One"})])

    def test_project_existing_id_missing_falls_back_to_name_with_warning(self) -> None:
        desired_state = self._desired_state()
        desired_state["projects"][0]["existing_id"] = "proj_missing"

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            projects=[{"id": "proj_1", "name": "Project One", "status": "active"}],
        )

        report = self._run_apply(desired_state, client)
        self.assertTrue(any("requested existing_id 'proj_missing'" in warning for warning in report["warnings"]))

    def test_project_group_role_change_reconciles_via_replace(self) -> None:
        desired_state = self._desired_state()
        desired_state["projects"][0]["groups"] = [{"group_key": "support_team", "project_role": "member"}]

        client = StrategyTestClient(
            groups=[{"id": "grp_1", "name": "Support Team"}],
            project_groups_by_project_id={"proj_1": [{"group_id": "grp_1", "role": "viewer"}]},
        )

        self._run_apply(desired_state, client)
        self.assertEqual(client.removed_project_groups, [("proj_1", "grp_1")])
        self.assertEqual(client.added_project_groups, [("proj_1", {"group_id": "grp_1", "role": "member"})])


if __name__ == "__main__":
    unittest.main()
