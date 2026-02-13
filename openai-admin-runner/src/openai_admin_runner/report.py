from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .utils import redact_sensitive, utc_now_iso


@dataclass
class ReportSummary:
    created: int = 0
    updated: int = 0
    deleted: int = 0
    unchanged: int = 0
    warnings: int = 0
    errors: int = 0


@dataclass
class ReconcileReport:
    mode: str
    generated_at: str = field(default_factory=utc_now_iso)
    summary: ReportSummary = field(default_factory=ReportSummary)
    actions: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    outputs: dict[str, Any] = field(
        default_factory=lambda: {
            "project_ids_by_key": {},
            "service_account_ids_by_key": {},
            "key_vault_secret_names": [],
            "project_runtime_base_urls": {},
        }
    )

    def add_action(
        self,
        *,
        resource_type: str,
        action: str,
        key: str | None = None,
        resource_id: str | None = None,
        status: str = "planned",
        message: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        if action == "create":
            self.summary.created += 1
        elif action in {"update", "assign"}:
            self.summary.updated += 1
        elif action in {"delete", "archive", "unassign"}:
            self.summary.deleted += 1
        elif action == "noop":
            self.summary.unchanged += 1

        self.actions.append(
            {
                "timestamp": utc_now_iso(),
                "resource_type": resource_type,
                "action": action,
                "key": key,
                "resource_id": resource_id,
                "status": status,
                "message": message,
                "details": redact_sensitive(details or {}),
            }
        )

    def add_warning(self, message: str) -> None:
        self.summary.warnings += 1
        self.warnings.append(message)

    def add_error(self, message: str) -> None:
        self.summary.errors += 1
        self.errors.append(message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "generated_at": self.generated_at,
            "summary": {
                "created": self.summary.created,
                "updated": self.summary.updated,
                "deleted": self.summary.deleted,
                "unchanged": self.summary.unchanged,
                "warnings": self.summary.warnings,
                "errors": self.summary.errors,
            },
            "warnings": self.warnings,
            "errors": self.errors,
            "actions": self.actions,
            "outputs": self.outputs,
        }
