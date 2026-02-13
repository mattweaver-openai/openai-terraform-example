from __future__ import annotations

import copy
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

SECRET_KEY_PATTERNS = (
    "api_key",
    "secret",
    "token",
    "password",
    "value",
)

KEY_PREFIX_PATTERN = re.compile(r"^sk-[A-Za-z0-9_-]+")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def deep_sort(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: deep_sort(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [deep_sort(v) for v in value]
    return value


def to_pretty_json(value: Any) -> str:
    return json.dumps(deep_sort(value), indent=2, sort_keys=True)


def redact_sensitive(value: Any) -> Any:
    """Recursively redact secret-like values from nested objects."""
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_l = key.lower()
            if any(pattern in key_l for pattern in SECRET_KEY_PATTERNS):
                if isinstance(item, str) and item:
                    redacted[key] = "***REDACTED***"
                elif isinstance(item, dict):
                    redacted[key] = redact_sensitive(item)
                else:
                    redacted[key] = "***REDACTED***"
            else:
                redacted[key] = redact_sensitive(item)
        return redacted

    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]

    if isinstance(value, str):
        if KEY_PREFIX_PATTERN.match(value):
            return "***REDACTED***"
    return value


def safe_copy(value: Any) -> Any:
    return copy.deepcopy(value)
