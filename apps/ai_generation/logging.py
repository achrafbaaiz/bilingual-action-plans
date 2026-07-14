"""Logging helpers for AI generation."""

import logging
from typing import Any

SENSITIVE_KEYS = {
    "api_key",
    "authorization",
    "credential",
    "password",
    "prompt",
    "secret",
    "token",
}
REDACTED = "[REDACTED]"


class RedactAISecretsFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_sensitive_data(record.msg)
        if isinstance(record.args, dict):
            record.args = redact_sensitive_data(record.args)
        elif record.args:
            record.args = tuple(redact_sensitive_data(arg) for arg in record.args)
        return True


def redact_sensitive_data(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: REDACTED if _is_sensitive_key(key) else redact_sensitive_data(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive_data(item) for item in value)
    return value


def _is_sensitive_key(key: Any) -> bool:
    lowered = str(key).lower()
    return any(term in lowered for term in SENSITIVE_KEYS)
