from __future__ import annotations

import json
import logging
import random
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)


@dataclass
class APIError(Exception):
    status_code: int
    message: str
    payload: dict[str, Any] | None = None

    def __str__(self) -> str:
        return f"OpenAI API error ({self.status_code}): {self.message}"


class OpenAIAdminClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: int = 30,
        max_retries: int = 5,
        backoff_base_seconds: float = 1.5,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        expected_status: set[int] | None = None,
    ) -> dict[str, Any]:
        if expected_status is None:
            expected_status = {200, 201}
            if method.upper() == "DELETE":
                expected_status = {200, 202, 204}
        query = {k: v for k, v in (query or {}).items() if v is not None}
        path = path if path.startswith("/") else f"/{path}"
        query_string = f"?{urlencode(query, doseq=True)}" if query else ""
        url = f"{self.base_url}{path}{query_string}"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": "openai-admin-runner/0.1.0",
            "X-Correlation-ID": str(uuid.uuid4()),
        }

        payload_bytes = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload_bytes = json.dumps(body).encode("utf-8")

        for attempt in range(1, self.max_retries + 1):
            request = Request(url=url, headers=headers, data=payload_bytes, method=method)
            try:
                with urlopen(request, timeout=self.timeout_seconds) as response:
                    status = response.getcode()
                    content_bytes = response.read() or b"{}"
                    content = json.loads(content_bytes.decode("utf-8"))
                    if status not in expected_status:
                        raise APIError(status_code=status, message="Unexpected status", payload=content)
                    return content

            except HTTPError as exc:
                response_body: dict[str, Any] | None = None
                raw_body = exc.read().decode("utf-8") if exc.fp else ""
                if raw_body:
                    try:
                        response_body = json.loads(raw_body)
                    except json.JSONDecodeError:
                        response_body = {"raw": raw_body}

                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                is_retriable = exc.code in {429, 500, 502, 503, 504}

                if is_retriable and attempt < self.max_retries:
                    sleep_for = self._compute_backoff(attempt, retry_after)
                    logger.warning(
                        "Retrying OpenAI request",
                        extra={
                            "attempt": attempt,
                            "method": method,
                            "path": path,
                            "status_code": exc.code,
                            "sleep_seconds": sleep_for,
                        },
                    )
                    time.sleep(sleep_for)
                    continue

                message = self._extract_error_message(response_body) or str(exc)
                raise APIError(status_code=exc.code, message=message, payload=response_body)

            except URLError as exc:
                if attempt < self.max_retries:
                    sleep_for = self._compute_backoff(attempt)
                    time.sleep(sleep_for)
                    continue
                raise APIError(status_code=0, message=f"Network error: {exc.reason}") from exc

        raise APIError(status_code=0, message="Request failed after retries")

    def _compute_backoff(self, attempt: int, retry_after: str | None = None) -> float:
        if retry_after:
            try:
                return max(float(retry_after), 0.0)
            except ValueError:
                pass
        base = self.backoff_base_seconds ** attempt
        return min(base + random.uniform(0.0, 0.4), 20.0)

    @staticmethod
    def _extract_error_message(payload: dict[str, Any] | None) -> str:
        if not payload:
            return "Request failed"
        if "error" in payload and isinstance(payload["error"], dict):
            return str(payload["error"].get("message") or payload["error"])
        if "message" in payload:
            return str(payload["message"])
        return str(payload)

    def _list_all(self, path: str, *, query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        query = dict(query or {})
        data: list[dict[str, Any]] = []

        while True:
            response = self._request("GET", path, query=query)
            page_data = response.get("data")
            if isinstance(page_data, list):
                data.extend(page_data)

            has_more = bool(response.get("has_more"))
            if not has_more:
                break

            if response.get("next_page"):
                query["page"] = response["next_page"]
            elif response.get("next"):
                query["after"] = response["next"]
            elif response.get("last_id"):
                query["after"] = response["last_id"]
            else:
                break

        return data

    def list_users(self, emails: list[str] | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if emails:
            query["emails"] = emails
        return self._list_all("/organization/users", query=query)

    def list_organization_roles(self) -> list[dict[str, Any]]:
        return self._list_all("/organization/roles")

    def create_organization_role(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/organization/roles", body=payload)

    def update_organization_role(self, role_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/roles/{role_id}", body=payload)

    def delete_organization_role(self, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/roles/{role_id}")

    def list_groups(self) -> list[dict[str, Any]]:
        return self._list_all("/organization/groups")

    def create_group(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/organization/groups", body=payload)

    def update_group(self, group_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/groups/{group_id}", body=payload)

    def delete_group(self, group_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/groups/{group_id}")

    def list_group_users(self, group_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/groups/{group_id}/users")

    def add_group_user(self, group_id: str, user_id: str) -> dict[str, Any]:
        return self._request("POST", f"/organization/groups/{group_id}/users", body={"user_id": user_id})

    def remove_group_user(self, group_id: str, user_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/groups/{group_id}/users/{user_id}")

    def list_group_roles(self, group_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/groups/{group_id}/roles")

    def assign_group_role(self, group_id: str, role_id: str) -> dict[str, Any]:
        return self._request("POST", f"/organization/groups/{group_id}/roles", body={"role_id": role_id})

    def unassign_group_role(self, group_id: str, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/groups/{group_id}/roles/{role_id}")

    def list_user_roles(self, user_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/users/{user_id}/roles")

    def assign_user_role(self, user_id: str, role_id: str) -> dict[str, Any]:
        return self._request("POST", f"/organization/users/{user_id}/roles", body={"role_id": role_id})

    def unassign_user_role(self, user_id: str, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/users/{user_id}/roles/{role_id}")

    def list_projects(self, include_archived: bool = True) -> list[dict[str, Any]]:
        return self._list_all("/organization/projects", query={"include_archived": include_archived})

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/organization/projects", body=payload)

    def modify_project(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}", body=payload)

    def archive_project(self, project_id: str) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/archive")

    def list_project_users(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/projects/{project_id}/users")

    def add_project_user(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/users", body=payload)

    def modify_project_user(self, project_id: str, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/users/{user_id}", body=payload)

    def delete_project_user(self, project_id: str, user_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/projects/{project_id}/users/{user_id}")

    def list_project_groups(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/projects/{project_id}/groups")

    def add_project_group(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/groups", body=payload)

    def remove_project_group(self, project_id: str, group_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/projects/{project_id}/groups/{group_id}")

    def list_project_roles(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/projects/{project_id}/roles")

    def create_project_role(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/projects/{project_id}/roles", body=payload)

    def update_project_role(self, project_id: str, role_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/projects/{project_id}/roles/{role_id}", body=payload)

    def delete_project_role(self, project_id: str, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/projects/{project_id}/roles/{role_id}")

    def list_project_group_role_assignments(self, project_id: str, group_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/projects/{project_id}/groups/{group_id}/roles")

    def assign_project_group_role(self, project_id: str, group_id: str, role_id: str) -> dict[str, Any]:
        return self._request("POST", f"/projects/{project_id}/groups/{group_id}/roles", body={"role_id": role_id})

    def unassign_project_group_role(self, project_id: str, group_id: str, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/projects/{project_id}/groups/{group_id}/roles/{role_id}")

    def list_project_user_role_assignments(self, project_id: str, user_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/projects/{project_id}/users/{user_id}/roles")

    def assign_project_user_role(self, project_id: str, user_id: str, role_id: str) -> dict[str, Any]:
        return self._request("POST", f"/projects/{project_id}/users/{user_id}/roles", body={"role_id": role_id})

    def unassign_project_user_role(self, project_id: str, user_id: str, role_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/projects/{project_id}/users/{user_id}/roles/{role_id}")

    def list_project_service_accounts(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/projects/{project_id}/service_accounts")

    def create_project_service_account(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/service_accounts", body=payload)

    def delete_project_service_account(self, project_id: str, service_account_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/projects/{project_id}/service_accounts/{service_account_id}")

    def list_project_api_keys(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/projects/{project_id}/api_keys")

    def retrieve_project_api_key(self, project_id: str, key_id: str) -> dict[str, Any]:
        return self._request("GET", f"/organization/projects/{project_id}/api_keys/{key_id}")

    def delete_project_api_key(self, project_id: str, key_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/projects/{project_id}/api_keys/{key_id}")

    def list_project_rate_limits(self, project_id: str) -> list[dict[str, Any]]:
        return self._list_all(f"/organization/projects/{project_id}/rate_limits")

    def update_project_rate_limit(self, project_id: str, rate_limit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/organization/projects/{project_id}/rate_limits/{rate_limit_id}", body=payload)

    def list_admin_api_keys(self) -> list[dict[str, Any]]:
        return self._list_all("/organization/admin_api_keys")

    def create_admin_api_key(self, name: str) -> dict[str, Any]:
        return self._request("POST", "/organization/admin_api_keys", body={"name": name})

    def retrieve_admin_api_key(self, key_id: str) -> dict[str, Any]:
        return self._request("GET", f"/organization/admin_api_keys/{key_id}")

    def delete_admin_api_key(self, key_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/organization/admin_api_keys/{key_id}")

    def list_audit_logs(self, query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return self._list_all("/organization/audit_logs", query=query)

    def usage_endpoint(self, endpoint: str, *, start_time: int, end_time: int | None = None, extra_query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        query = {"start_time": start_time}
        if end_time is not None:
            query["end_time"] = end_time
        if extra_query:
            query.update(extra_query)
        return self._list_all(endpoint, query=query)
