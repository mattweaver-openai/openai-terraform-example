from __future__ import annotations

import unittest

from openai_admin_runner.key_vault import (
    KeyVaultError,
    extract_vault_name_from_resource_id,
    parse_secret_uri,
    resource_id_to_vault_url,
)


class KeyVaultParsingTests(unittest.TestCase):
    def test_resource_id_to_url(self) -> None:
        resource_id = (
            "/subscriptions/111/resourceGroups/rg/providers/"
            "Microsoft.KeyVault/vaults/my-vault"
        )
        self.assertEqual(extract_vault_name_from_resource_id(resource_id), "my-vault")
        self.assertEqual(resource_id_to_vault_url(resource_id), "https://my-vault.vault.azure.net")

    def test_parse_secret_uri_with_version(self) -> None:
        parsed = parse_secret_uri("https://my-vault.vault.azure.net/secrets/openai-admin/123")
        self.assertEqual(parsed.vault_url, "https://my-vault.vault.azure.net")
        self.assertEqual(parsed.secret_name, "openai-admin")
        self.assertEqual(parsed.secret_version, "123")

    def test_invalid_uri_fails(self) -> None:
        with self.assertRaises(KeyVaultError):
            parse_secret_uri("not-a-uri")


if __name__ == "__main__":
    unittest.main()
