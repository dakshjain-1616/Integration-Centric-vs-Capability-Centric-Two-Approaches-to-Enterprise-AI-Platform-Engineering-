"""Data exfiltration protection — detects and prevents sensitive data leaks."""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger("neo_mcp.security.exfiltration_protection")


class ExfiltrationProtector:
    """Detects and prevents data exfiltration from tool outputs.

    Identifies PII, secrets, and sensitive data patterns in outputs.
    """

    def __init__(self) -> None:
        self._pii_patterns: list[tuple[str, re.Pattern]] = [
            ("email", re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")),
            ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
            ("phone", re.compile(r"\b\+?1?\d{10,15}\b")),
            ("credit_card", re.compile(r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b")),
            ("ip_address", re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")),
            ("api_key", re.compile(r"(?:api[-_]?key|api[-_]?secret|access[-_]?token)['\"]?\s*[:=]\s*['\"]?[a-zA-Z0-9_\-]{16,}", re.IGNORECASE)),
            ("password", re.compile(r"(?:password|passwd|pwd)['\"]?\s*[:=]\s*['\"]?[^'\"]{8,}", re.IGNORECASE)),
            ("jwt", re.compile(r"eyJ[a-zA-Z0-9_-]+\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+")),
            ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
            ("slack_token", re.compile(r"xox[baprs]-[a-zA-Z0-9-]+")),
        ]

    def scan(self, data: Any, max_depth: int = 5) -> dict[str, Any]:
        """Scan data for exfiltration of sensitive information.

        Args:
            data: The data to scan (string, dict, list, or nested structure)
            max_depth: Maximum recursion depth for nested structures

        Returns:
            Dict with 'detected' (bool), 'findings' (list of dicts),
            'score' (float 0-1), 'sanitized_copy' (data with PII redacted)
        """
        if isinstance(data, str):
            return self._scan_string(data)
        elif isinstance(data, dict) and max_depth > 0:
            return self._scan_dict(data, max_depth - 1)
        elif isinstance(data, list) and max_depth > 0:
            return self._scan_list(data, max_depth - 1)
        return {"detected": False, "findings": [], "score": 0.0, "sanitized_copy": data}

    def _scan_string(self, text: str) -> dict[str, Any]:
        findings = []
        sanitized = text

        for pii_type, pattern in self._pii_patterns:
            matches = pattern.findall(text)
            if matches:
                findings.append({
                    "type": pii_type,
                    "count": len(matches),
                    "severity": "high" if pii_type in ("credit_card", "ssn", "password", "api_key") else "medium",
                    "preview": matches[0][:20] + "..." if len(matches[0]) > 20 else matches[0],
                })
                # Redact in sanitized copy
                sanitized = pattern.sub(f"[REDACTED_{pii_type.upper()}]", sanitized)

        return {
            "detected": len(findings) > 0,
            "findings": findings,
            "score": min(len(findings) * 0.25, 1.0),
            "sanitized_copy": sanitized,
        }

    def _scan_dict(self, data: dict, depth: int) -> dict[str, Any]:
        all_findings = []
        sanitized: dict[str, Any] = {}

        for key, value in data.items():
            result = self.scan(value, depth)
            all_findings.extend(result["findings"])
            sanitized[key] = result.get("sanitized_copy", value)

        return {
            "detected": len(all_findings) > 0,
            "findings": all_findings,
            "score": min(len(all_findings) * 0.25, 1.0),
            "sanitized_copy": sanitized,
        }

    def _scan_list(self, data: list, depth: int) -> dict[str, Any]:
        all_findings = []
        sanitized: list[Any] = []

        for item in data:
            result = self.scan(item, depth)
            all_findings.extend(result["findings"])
            sanitized.append(result.get("sanitized_copy", item))

        return {
            "detected": len(all_findings) > 0,
            "findings": all_findings,
            "score": min(len(all_findings) * 0.25, 1.0),
            "sanitized_copy": sanitized,
        }

    def sanitize_output(self, data: Any) -> Any:
        """Sanitize data by redacting sensitive information."""
        result = self.scan(data)
        return result.get("sanitized_copy", data)