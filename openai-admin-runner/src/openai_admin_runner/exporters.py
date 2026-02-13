from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .api_client import OpenAIAdminClient
from .utils import utc_now_iso

USAGE_ENDPOINTS = [
    "/organization/costs",
    "/organization/usage/completions",
    "/organization/usage/embeddings",
    "/organization/usage/images",
    "/organization/usage/audio_speeches",
    "/organization/usage/audio_transcriptions",
    "/organization/usage/code_interpreter_sessions",
    "/organization/usage/moderations",
    "/organization/usage/vector_stores",
]


def export_usage(
    client: OpenAIAdminClient,
    *,
    start_time: int,
    end_time: int,
    out_path: str,
) -> dict[str, Any]:
    aggregate: dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "start_time": start_time,
        "end_time": end_time,
        "endpoints": {},
    }

    for endpoint in USAGE_ENDPOINTS:
        try:
            data = client.usage_endpoint(endpoint, start_time=start_time, end_time=end_time)
            aggregate["endpoints"][endpoint] = {"status": "ok", "records": data}
        except Exception as exc:  # pragma: no cover - network/runtime dependent
            aggregate["endpoints"][endpoint] = {"status": "error", "error": str(exc), "records": []}

    output_file = Path(out_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    if output_file.suffix.lower() == ".csv":
        _write_usage_csv(aggregate, output_file)
    else:
        output_file.write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")

    return aggregate


def export_audit_logs(
    client: OpenAIAdminClient,
    *,
    start_time: int | None,
    end_time: int | None,
    out_path: str,
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if start_time is not None or end_time is not None:
        effective_at: dict[str, int] = {}
        if start_time is not None:
            effective_at["gte"] = start_time
        if end_time is not None:
            effective_at["lte"] = end_time
        query["effective_at"] = effective_at

    logs = client.list_audit_logs(query=query)
    payload = {
        "generated_at": utc_now_iso(),
        "query": query,
        "count": len(logs),
        "records": logs,
    }

    output_file = Path(out_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return payload


def _write_usage_csv(aggregate: dict[str, Any], output_file: Path) -> None:
    fieldnames = [
        "endpoint",
        "bucket_start_time",
        "bucket_end_time",
        "result_object",
        "result_json",
    ]

    with output_file.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()

        for endpoint, payload in aggregate["endpoints"].items():
            if payload.get("status") != "ok":
                writer.writerow(
                    {
                        "endpoint": endpoint,
                        "bucket_start_time": "",
                        "bucket_end_time": "",
                        "result_object": "error",
                        "result_json": json.dumps({"error": payload.get("error")}),
                    }
                )
                continue

            for bucket in payload.get("records", []):
                start = bucket.get("start_time", "")
                end = bucket.get("end_time", "")
                for result in bucket.get("results", []):
                    writer.writerow(
                        {
                            "endpoint": endpoint,
                            "bucket_start_time": start,
                            "bucket_end_time": end,
                            "result_object": result.get("object", ""),
                            "result_json": json.dumps(result, sort_keys=True),
                        }
                    )
