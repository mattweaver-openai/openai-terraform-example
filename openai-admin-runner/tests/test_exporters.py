from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from openai_admin_runner.exporters import export_audit_logs, export_usage


class FakeExportClient:
    def usage_endpoint(self, endpoint: str, *, start_time: int, end_time: int | None = None, extra_query=None):
        _ = extra_query
        return [
            {
                "start_time": start_time,
                "end_time": end_time,
                "results": [{"object": "usage.bucket", "endpoint": endpoint, "value": 1}],
            }
        ]

    def list_audit_logs(self, query=None):
        _ = query
        return [{"id": "log_1", "action": "project.created"}]


class ExporterTests(unittest.TestCase):
    def test_usage_export_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "usage.json"
            payload = export_usage(FakeExportClient(), start_time=100, end_time=200, out_path=str(out))
            self.assertTrue(out.exists())
            parsed = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(parsed["start_time"], 100)
            self.assertIn("/organization/costs", parsed["endpoints"])
            self.assertEqual(payload["start_time"], 100)

    def test_usage_export_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "usage.csv"
            export_usage(FakeExportClient(), start_time=100, end_time=200, out_path=str(out))
            self.assertTrue(out.exists())
            content = out.read_text(encoding="utf-8")
            self.assertIn("endpoint,bucket_start_time", content)
            self.assertIn("/organization/costs", content)

    def test_audit_export_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "audit.json"
            payload = export_audit_logs(FakeExportClient(), start_time=100, end_time=200, out_path=str(out))
            self.assertTrue(out.exists())
            parsed = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(parsed["count"], 1)
            self.assertEqual(payload["count"], 1)


if __name__ == "__main__":
    unittest.main()
