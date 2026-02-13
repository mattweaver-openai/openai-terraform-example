#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any


def _read_query() -> dict[str, str]:
    payload = sys.stdin.read()
    if not payload.strip():
        return {}
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("external data query must be a JSON object")
    return {str(k): "" if v is None else str(v) for k, v in data.items()}


def _last_lines(text: str, count: int = 20) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return "\n".join(lines[-count:])


def _summary_fields(report_path: Path) -> dict[str, str]:
    if not report_path.exists():
        return {}
    try:
        payload = json.loads(report_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}

    summary = payload.get("summary") if isinstance(payload, dict) else None
    if not isinstance(summary, dict):
        return {}

    return {
        "summary_created": str(summary.get("created", "")),
        "summary_updated": str(summary.get("updated", "")),
        "summary_deleted": str(summary.get("deleted", "")),
        "summary_unchanged": str(summary.get("unchanged", "")),
        "summary_warnings": str(summary.get("warnings", "")),
        "summary_errors": str(summary.get("errors", "")),
    }


def main() -> int:
    query = _read_query()

    runner_command = query.get("runner_command", "openai-admin-runner")
    desired_state_path = query["desired_state_path"]
    plan_output_path = query["plan_output_path"]

    runner_parts = shlex.split(runner_command)
    if not runner_parts:
        raise ValueError("runner_command cannot be empty")

    cmd = runner_parts + [
        "plan",
        "--config",
        desired_state_path,
        "--out",
        plan_output_path,
        "--allow-archive",
        query.get("allow_archive", "false"),
        "--prune",
        query.get("prune", "false"),
        "--allow-admin-key-write",
        query.get("allow_admin_key_write", "false"),
    ]

    if query.get("key_vault_id"):
        cmd.extend(["--key-vault-id", query["key_vault_id"]])
    if query.get("key_vault_url"):
        cmd.extend(["--key-vault-url", query["key_vault_url"]])

    env = os.environ.copy()
    if query.get("openai_base_url"):
        env["OPENAI_BASE_URL"] = query["openai_base_url"]
    if query.get("openai_admin_key_secret_uri"):
        env["OPENAI_ADMIN_KEY_SECRET_URI"] = query["openai_admin_key_secret_uri"]
    if query.get("key_vault_id"):
        env["KEY_VAULT_ID"] = query["key_vault_id"]
    if query.get("key_vault_url"):
        env["KEY_VAULT_URL"] = query["key_vault_url"]

    working_dir = query.get("runner_working_dir") or None

    try:
        completed = subprocess.run(
            cmd,
            cwd=working_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        result = {
            "status": "error",
            "code": "127",
            "report_path": plan_output_path,
            "stdout_tail": "",
            "stderr_tail": str(exc),
        }
        print(json.dumps(result))
        return 127

    result: dict[str, Any] = {
        "status": "ok" if completed.returncode == 0 else "error",
        "code": str(completed.returncode),
        "report_path": plan_output_path,
        "stdout_tail": _last_lines(completed.stdout),
        "stderr_tail": _last_lines(completed.stderr),
    }
    result.update(_summary_fields(Path(plan_output_path)))

    print(json.dumps(result))

    if completed.returncode != 0:
        return completed.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
