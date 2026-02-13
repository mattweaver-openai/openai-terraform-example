from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse


class KeyVaultError(Exception):
    pass


def extract_vault_name_from_resource_id(resource_id: str) -> str:
    match = re.search(r"/providers/Microsoft\.KeyVault/vaults/([^/]+)", resource_id, re.IGNORECASE)
    if not match:
        raise KeyVaultError(f"Unable to parse vault name from resource ID: {resource_id}")
    return match.group(1)


def resource_id_to_vault_url(resource_id: str) -> str:
    name = extract_vault_name_from_resource_id(resource_id)
    return f"https://{name}.vault.azure.net"


@dataclass
class SecretUriParts:
    vault_url: str
    secret_name: str
    secret_version: Optional[str]


def parse_secret_uri(secret_uri: str) -> SecretUriParts:
    parsed = urlparse(secret_uri)
    if parsed.scheme != "https" or not parsed.netloc:
        raise KeyVaultError(f"Invalid secret URI: {secret_uri}")

    path = parsed.path.strip("/").split("/")
    if len(path) < 2 or path[0] != "secrets":
        raise KeyVaultError(f"Secret URI must use /secrets/<name>[/<version>]: {secret_uri}")

    secret_name = path[1]
    secret_version = path[2] if len(path) > 2 else None
    return SecretUriParts(vault_url=f"https://{parsed.netloc}", secret_name=secret_name, secret_version=secret_version)


class KeyVaultClient:
    def __init__(self, vault_url: str):
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError as exc:
            raise KeyVaultError(
                "Azure Key Vault libraries are required. Install azure-identity and azure-keyvault-secrets."
            ) from exc

        self._credential = DefaultAzureCredential()
        self._client = SecretClient(vault_url=vault_url, credential=self._credential)

    def set_secret(self, name: str, value: str) -> None:
        self._client.set_secret(name=name, value=value)

    def get_secret(self, name: str, version: str | None = None) -> str:
        secret = self._client.get_secret(name=name, version=version)
        return secret.value


class KeyVaultWriter:
    def __init__(self, key_vault_url: str | None = None, key_vault_id: str | None = None):
        if not key_vault_url and not key_vault_id:
            raise KeyVaultError("Either key_vault_url or key_vault_id must be provided")
        vault_url = key_vault_url or resource_id_to_vault_url(key_vault_id or "")
        self.vault_url = vault_url
        self.client = KeyVaultClient(vault_url=vault_url)

    def write_secret(self, secret_name: str, secret_value: str) -> None:
        self.client.set_secret(name=secret_name, value=secret_value)


def resolve_openai_admin_key(admin_key: str | None, secret_uri: str | None) -> str:
    if admin_key:
        return admin_key

    if not secret_uri:
        raise KeyVaultError("OPENAI_ADMIN_KEY is not set and no secret URI was provided")

    parts = parse_secret_uri(secret_uri)
    client = KeyVaultClient(vault_url=parts.vault_url)
    return client.get_secret(name=parts.secret_name, version=parts.secret_version)
