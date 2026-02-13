from __future__ import annotations

import unittest

from openai_admin_runner.utils import redact_sensitive


class RedactionTests(unittest.TestCase):
    def test_redacts_secret_like_keys(self) -> None:
        payload = {
            "api_key": "sk-live-secret",
            "nested": {"token": "abc", "safe": "ok"},
            "items": [{"value": "secret-value"}],
        }
        redacted = redact_sensitive(payload)
        self.assertEqual(redacted["api_key"], "***REDACTED***")
        self.assertEqual(redacted["nested"]["token"], "***REDACTED***")
        self.assertEqual(redacted["nested"]["safe"], "ok")
        self.assertEqual(redacted["items"][0]["value"], "***REDACTED***")

    def test_redacts_sk_prefixed_strings(self) -> None:
        payload = ["sk-abc123", "safe"]
        redacted = redact_sensitive(payload)
        self.assertEqual(redacted[0], "***REDACTED***")
        self.assertEqual(redacted[1], "safe")


if __name__ == "__main__":
    unittest.main()
