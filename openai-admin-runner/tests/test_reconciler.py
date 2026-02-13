from __future__ import annotations

import json
import unittest
from dataclasses import dataclass, field
from typing import Any

from openai_admin_runner.reconciler import ReconcileOptions, Reconciler


@dataclass
class FakeKeyVaultWriter:
    writes: list[tuple[str, str]] = field(default_factory=list)

    def write_secret(self, secret_name: str, secret_value: str) -> None:
        self.writes.append((secret_name, secret_value))


class FakeAdminClient:
    def __init__(
        self,
        *,
        existing_service_accounts: list[dict[str, Any]] | None = None,
        existing_admin_api_keys: list[dict[str, Any]] | None = None,
    ):
        self._existing_service_accounts = existing_service_accounts or []
        self._existing_admin_api_keys = existing_admin_api_keys or []
        self.created_service_accounts: list[dict[str, Any]] = []
        self.created_admin_api_keys: list[str] = []

    def list_users(self) -> list[dict[str, Any]]:
        return []

    def list_organization_roles(self) -> list[dict[str, Any]]:
        return []

    def list_groups(self) -> list[dict[str, Any]]:
        return []

    def list_projects(self, include_archived: bool = True) -> list[dict[str, Any]]:
        _ = include_archived
        return [{"id": "proj_123", "name": "Project One", "status": "active"}]

    def list_project_roles(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def list_project_groups(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def list_project_users(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def list_project_service_accounts(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return list(self._existing_service_accounts)

    def create_project_service_account(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.created_service_accounts.append({"project_id": project_id, **payload})
        return {
            "id": "sa_123",
            "name": payload["name"],
            "api_key": {"value": "sk-onetime-secret"},
        }

    def list_project_rate_limits(self, project_id: str) -> list[dict[str, Any]]:
        _ = project_id
        return []

    def list_admin_api_keys(self) -> list[dict[str, Any]]:
        return list(self._existing_admin_api_keys)

    def create_admin_api_key(self, name: str) -> dict[str, Any]:
        self.created_admin_api_keys.append(name)
        return {"id": "admin_key_123", "name": name, "value": "sk-admin-onetime-secret"}


class ReconcilerTests(unittest.TestCase):
    def _desired_state(self, rotate: bool = False) -> dict[str, Any]:
        return {
            "schema_version": "v1",
            "organization": {
                "residency_default": "eu",
                "domain_prefix_default": "eu.api.openai.com",
                "groups": [],
                "roles": [],
                "role_bindings": [],
                "admin_api_keys": [],
            },
            "projects": [
                {
                    "key": "project_one",
                    "name": "Project One",
                    "residency": "eu",
                    "runtime_domain_prefix": "eu.api.openai.com",
                    "enforce_domain_prefix": True,
                    "groups": [],
                    "users_exceptions": [],
                    "roles": [],
                    "role_bindings": [],
                    "service_accounts": [
                        {
                            "key": "runtime",
                            "name": "runtime",
                            "role": "member",
                            "key_vault_secret_name": "openai-project-one-runtime",
                            "rotate": rotate,
                        }
                    ],
                    "rate_limits": [],
                    "project_api_keys_delete": [],
                }
            ],
        }

    def test_service_account_creation_writes_secret_to_key_vault(self) -> None:
        client = FakeAdminClient()
        key_vault_writer = FakeKeyVaultWriter()

        reconciler = Reconciler(
            client=client,
            desired_state=self._desired_state(),
            options=ReconcileOptions(allow_archive=False, prune=False),
            key_vault_writer=key_vault_writer,
        )

        report = reconciler.apply()
        self.assertEqual(key_vault_writer.writes, [("openai-project-one-runtime", "sk-onetime-secret")])
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(len(client.created_service_accounts), 1)
        self.assertNotIn("sk-onetime-secret", json.dumps(report))

    def test_missing_key_vault_writer_surfaces_error(self) -> None:
        client = FakeAdminClient()
        reconciler = Reconciler(
            client=client,
            desired_state=self._desired_state(),
            options=ReconcileOptions(allow_archive=False, prune=False),
            key_vault_writer=None,
        )

        report = reconciler.apply()
        self.assertGreaterEqual(report["summary"]["errors"], 1)
        self.assertTrue(any("without Key Vault writer" in err for err in report["errors"]))
        self.assertEqual(len(client.created_service_accounts), 0)

    def test_existing_service_account_with_rotate_sets_warning(self) -> None:
        client = FakeAdminClient(existing_service_accounts=[{"id": "sa_existing", "name": "runtime"}])
        key_vault_writer = FakeKeyVaultWriter()

        reconciler = Reconciler(
            client=client,
            desired_state=self._desired_state(rotate=True),
            options=ReconcileOptions(allow_archive=False, prune=False),
            key_vault_writer=key_vault_writer,
        )

        report = reconciler.apply()
        self.assertEqual(len(client.created_service_accounts), 0)
        self.assertTrue(any("rotate=true" in warning for warning in report["warnings"]))

    def test_admin_api_key_creation_writes_secret_to_key_vault(self) -> None:
        client = FakeAdminClient()
        key_vault_writer = FakeKeyVaultWriter()
        desired_state = self._desired_state()
        desired_state["projects"][0]["service_accounts"] = []
        desired_state["organization"]["admin_api_keys"] = [
            {
                "op": "create",
                "name": "automation-admin-key",
                "key_vault_secret_name": "openai-automation-admin-key",
            }
        ]

        reconciler = Reconciler(
            client=client,
            desired_state=desired_state,
            options=ReconcileOptions(allow_archive=False, prune=False, allow_admin_key_write=True),
            key_vault_writer=key_vault_writer,
        )

        report = reconciler.apply()
        self.assertEqual(client.created_admin_api_keys, ["automation-admin-key"])
        self.assertEqual(key_vault_writer.writes, [("openai-automation-admin-key", "sk-admin-onetime-secret")])
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertNotIn("sk-admin-onetime-secret", json.dumps(report))

    def test_admin_api_key_creation_without_key_vault_writer_is_blocked(self) -> None:
        client = FakeAdminClient()
        desired_state = self._desired_state()
        desired_state["projects"][0]["service_accounts"] = []
        desired_state["organization"]["admin_api_keys"] = [
            {
                "op": "create",
                "name": "automation-admin-key",
                "key_vault_secret_name": "openai-automation-admin-key",
            }
        ]

        reconciler = Reconciler(
            client=client,
            desired_state=desired_state,
            options=ReconcileOptions(allow_archive=False, prune=False, allow_admin_key_write=True),
            key_vault_writer=None,
        )

        report = reconciler.apply()
        self.assertEqual(client.created_admin_api_keys, [])
        self.assertGreaterEqual(report["summary"]["errors"], 1)
        self.assertTrue(any("Cannot create admin API key" in err for err in report["errors"]))


if __name__ == "__main__":
    unittest.main()
