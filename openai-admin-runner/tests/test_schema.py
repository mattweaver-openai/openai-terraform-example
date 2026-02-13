from __future__ import annotations

import unittest

from openai_admin_runner.schema import SchemaValidationError, validate_config


class SchemaValidationTests(unittest.TestCase):
    def _base_config(self) -> dict:
        return {
            "schema_version": "v1",
            "organization": {
                "residency_default": "eu",
                "domain_prefix_default": "eu.api.openai.com",
                "groups": [{"key": "support_team", "name": "Support Team"}],
                "roles": [
                    {
                        "key": "api_group_manager",
                        "scope": "organization",
                        "role_name": "API Group Manager",
                        "permissions": ["api.groups.read", "api.groups.write"],
                    }
                ],
                "role_bindings": [],
            },
            "projects": [{"key": "proj_a", "name": "Project A"}],
        }

    def test_valid_config_normalizes_runtime_prefix(self) -> None:
        config = self._base_config()

        normalized = validate_config(config)
        project = normalized["projects"][0]
        self.assertEqual(project["residency"], "eu")
        self.assertEqual(project["runtime_domain_prefix"], "eu.api.openai.com")
        self.assertEqual(normalized["organization"]["users_strategy"], "additive")
        self.assertEqual(normalized["organization"]["role_bindings_strategy"], "additive")
        self.assertEqual(project["groups_strategy"], "additive")
        self.assertEqual(project["users_exceptions_strategy"], "additive")
        self.assertEqual(project["role_bindings_strategy"], "additive")

    def test_duplicate_group_key_fails(self) -> None:
        config = self._base_config()
        config["organization"]["groups"] = [{"key": "dup", "name": "A"}, {"key": "dup", "name": "B"}]
        config["organization"]["roles"] = []

        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_unknown_org_role_binding_key_fails(self) -> None:
        config = self._base_config()
        config["organization"]["roles"] = []
        config["organization"]["role_bindings"] = [
            {"subject_type": "group", "subject_key": "support_team", "role_key": "missing"}
        ]

        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_organization_user_reference_requires_known_group(self) -> None:
        config = self._base_config()
        config["organization"]["users"] = [{"email": "user@example.com", "group_key": "unknown"}]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_project_api_keys_delete_must_be_strings(self) -> None:
        config = self._base_config()
        config["projects"][0]["project_api_keys_delete"] = ["pk_123", 99]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_admin_api_key_delete_requires_identifier(self) -> None:
        config = self._base_config()
        config["organization"]["admin_api_keys"] = [{"op": "delete"}]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_admin_api_key_create_requires_secret_name(self) -> None:
        config = self._base_config()
        config["organization"]["admin_api_keys"] = [{"op": "create", "name": "automation-admin"}]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_admin_api_key_create_secret_name_must_be_unique(self) -> None:
        config = self._base_config()
        config["organization"]["admin_api_keys"] = [
            {"op": "create", "name": "automation-admin-a", "key_vault_secret_name": "openai-admin-key"},
            {"op": "create", "name": "automation-admin-b", "key_vault_secret_name": "openai-admin-key"},
        ]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_protected_projects_must_be_strings(self) -> None:
        config = self._base_config()
        config["organization"]["protected_projects"] = ["critical-prod", 7]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_project_role_binding_must_reference_existing_role_key(self) -> None:
        config = self._base_config()
        config["projects"][0]["role_bindings"] = [
            {"subject_type": "group", "subject_key": "support_team", "role_key": "missing"}
        ]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_invalid_reconcile_strategy_fails(self) -> None:
        config = self._base_config()
        config["organization"]["users_strategy"] = "invalid"
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_duplicate_group_scim_external_id_fails(self) -> None:
        config = self._base_config()
        config["organization"]["groups"] = [
            {"key": "group_a", "name": "Group A", "scim_external_id": "aad-1"},
            {"key": "group_b", "name": "Group B", "scim_external_id": "aad-1"},
        ]
        config["organization"]["roles"] = []
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_duplicate_group_existing_id_fails(self) -> None:
        config = self._base_config()
        config["organization"]["groups"] = [
            {"key": "group_a", "name": "Group A", "existing_id": "group_1"},
            {"key": "group_b", "name": "Group B", "existing_id": "group_1"},
        ]
        config["organization"]["roles"] = []
        with self.assertRaises(SchemaValidationError):
            validate_config(config)

    def test_duplicate_project_existing_id_fails(self) -> None:
        config = self._base_config()
        config["projects"] = [
            {"key": "project_a", "name": "Project A", "existing_id": "proj_1"},
            {"key": "project_b", "name": "Project B", "existing_id": "proj_1"},
        ]
        with self.assertRaises(SchemaValidationError):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
