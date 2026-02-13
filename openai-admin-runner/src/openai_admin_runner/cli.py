from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any

from .api_client import OpenAIAdminClient
from .config import ConfigLoadError, load_desired_state
from .exporters import export_audit_logs, export_usage
from .key_vault import KeyVaultError, KeyVaultWriter, resolve_openai_admin_key
from .reconciler import ReconcileOptions, Reconciler
from .schema import SchemaValidationError
from .utils import redact_sensitive

LOGGER = logging.getLogger("openai_admin_runner")


def _parse_bool(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in {"1", "true", "yes", "y", "on"}:
        return True
    if lowered in {"0", "false", "no", "n", "off"}:
        return False
    raise argparse.ArgumentTypeError(f"Invalid boolean value '{value}'")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OpenAI Admin API reconciliation runner")
    parser.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "INFO"))

    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="Generate reconciliation plan")
    _add_reconcile_args(plan_parser)
    plan_parser.add_argument("--out", required=True, help="Output JSON plan path")

    apply_parser = subparsers.add_parser("apply", help="Apply reconciliation")
    _add_reconcile_args(apply_parser)
    apply_parser.add_argument("--report", required=True, help="Output JSON report path")

    usage_parser = subparsers.add_parser("export-usage", help="Export usage and costs")
    _add_client_args(usage_parser)
    usage_parser.add_argument("--start", type=int, required=True, help="Unix start timestamp")
    usage_parser.add_argument("--end", type=int, required=True, help="Unix end timestamp")
    usage_parser.add_argument("--out", required=True, help="Output path (.json or .csv)")

    audit_parser = subparsers.add_parser("export-audit", help="Export organization audit logs")
    _add_client_args(audit_parser)
    audit_parser.add_argument("--start", type=int, required=False, help="Unix start timestamp")
    audit_parser.add_argument("--end", type=int, required=False, help="Unix end timestamp")
    audit_parser.add_argument("--out", required=True, help="Output JSON path")

    return parser


def _add_client_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--openai-base-url",
        default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        help="OpenAI API base URL",
    )
    parser.add_argument(
        "--openai-admin-key-secret-uri",
        default=os.getenv("OPENAI_ADMIN_KEY_SECRET_URI"),
        help="Optional Key Vault secret URI for admin key",
    )


def _add_reconcile_args(parser: argparse.ArgumentParser) -> None:
    _add_client_args(parser)
    parser.add_argument("--config", required=True, help="Desired state YAML path")
    parser.add_argument("--allow-archive", type=_parse_bool, default=False)
    parser.add_argument("--prune", type=_parse_bool, default=False)
    parser.add_argument("--allow-admin-key-write", type=_parse_bool, default=False)
    parser.add_argument("--key-vault-id", default=os.getenv("KEY_VAULT_ID"), help="Azure Key Vault resource ID")
    parser.add_argument("--key-vault-url", default=os.getenv("KEY_VAULT_URL"), help="Azure Key Vault URL")


def _configure_logging(level: str) -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _build_client(args: argparse.Namespace) -> OpenAIAdminClient:
    admin_key = os.getenv("OPENAI_ADMIN_KEY")
    try:
        resolved_key = resolve_openai_admin_key(admin_key=admin_key, secret_uri=args.openai_admin_key_secret_uri)
    except KeyVaultError as exc:
        raise SystemExit(f"Authentication error: {exc}")

    return OpenAIAdminClient(api_key=resolved_key, base_url=args.openai_base_url)


def _write_json(path: str, payload: dict[str, Any]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.log_level)

    if args.command in {"plan", "apply", "export-usage", "export-audit"}:
        client = _build_client(args)

    if args.command in {"plan", "apply"}:
        try:
            desired_state = load_desired_state(args.config)
        except ConfigLoadError as exc:
            raise SystemExit(f"Config error: {exc}")
        except SchemaValidationError as exc:
            raise SystemExit(f"Schema validation error: {exc}")

        key_vault_writer = None
        if args.key_vault_id or args.key_vault_url:
            try:
                key_vault_writer = KeyVaultWriter(key_vault_url=args.key_vault_url, key_vault_id=args.key_vault_id)
            except KeyVaultError as exc:
                raise SystemExit(f"Key Vault initialization error: {exc}")

        options = ReconcileOptions(
            allow_archive=args.allow_archive,
            prune=args.prune,
            allow_admin_key_write=args.allow_admin_key_write,
        )

        reconciler = Reconciler(
            client=client,
            desired_state=desired_state,
            options=options,
            key_vault_writer=key_vault_writer,
        )

        payload = reconciler.plan() if args.command == "plan" else reconciler.apply()
        payload = redact_sensitive(payload)
        output_path = args.out if args.command == "plan" else args.report
        _write_json(output_path, payload)

        summary = payload.get("summary", {})
        LOGGER.info("Completed %s", args.command)
        LOGGER.info("Summary: %s", json.dumps(summary, sort_keys=True))
        return 0 if summary.get("errors", 0) == 0 else 2

    if args.command == "export-usage":
        payload = export_usage(client, start_time=args.start, end_time=args.end, out_path=args.out)
        status = {k: v.get("status") for k, v in payload.get("endpoints", {}).items()}
        LOGGER.info("Usage export completed: %s", json.dumps(status, sort_keys=True))
        return 0

    if args.command == "export-audit":
        payload = export_audit_logs(client, start_time=args.start, end_time=args.end, out_path=args.out)
        LOGGER.info("Audit export completed with %s records", payload.get("count"))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
