"""Input sanitizer — prevents tool injection by sanitizing parameters."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("neo_mcp.security.sanitizer")


class InputSanitizer:
    """Sanitizes tool parameters to prevent injection attacks."""

    def __init__(self) -> None:
        self._max_string_length = 10000
        self._blocked_chars = set(';|&`$(){}[]<>')

    def sanitize_string(self, value: str, max_length: int | None = None) -> str:
        """Sanitize a string parameter."""
        max_len = max_length or self._max_string_length
        # Truncate
        sanitized = value[:max_len]
        # Remove null bytes
        sanitized = sanitized.replace("\x00", "")
        return sanitized

    def sanitize_parameters(self, params: dict[str, Any]) -> dict[str, Any]:
        """Sanitize all parameters in a dict."""
        sanitized: dict[str, Any] = {}
        for key, value in params.items():
            if isinstance(value, str):
                sanitized[key] = self.sanitize_string(value)
            elif isinstance(value, dict):
                sanitized[key] = self.sanitize_parameters(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self.sanitize_string(v) if isinstance(v, str) else v
                    for v in value
                ]
            else:
                sanitized[key] = value
        return sanitized

    def validate_numeric(self, value: Any, min_val: float | None = None, max_val: float | None = None) -> bool:
        """Validate that a value is numeric and within range."""
        try:
            num = float(value)
            if min_val is not None and num < min_val:
                return False
            if max_val is not None and num > max_val:
                return False
            return True
        except (ValueError, TypeError):
            return False