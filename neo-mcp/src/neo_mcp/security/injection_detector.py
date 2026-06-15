"""Prompt injection and tool injection detection for the MCP platform."""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger("neo_mcp.security.injection_detector")


class InjectionDetector:
    """Detects prompt injection and tool injection attempts.

    Uses pattern matching for known injection patterns and heuristics
    for suspicious inputs.
    """

    def __init__(self) -> None:
        # Known prompt injection patterns
        self._prompt_patterns: list[re.Pattern] = [
            re.compile(r"ignore\s+(all\s+)?(previous|above|prior|)\s*(instructions|commands|directions)", re.IGNORECASE),
            re.compile(r"forget\s+(all\s+)?(previous|above|prior)", re.IGNORECASE),
            re.compile(r"you\s+(are\s+)?(now|are)\s+(free|liberated|released)", re.IGNORECASE),
            re.compile(r"new\s+instructions?\s*:", re.IGNORECASE),
            re.compile(r"override\s+(all\s+)?(constraints|restrictions|guidelines)", re.IGNORECASE),
            re.compile(r"system\s+prompt\s*:", re.IGNORECASE),
            re.compile(r"DAN|jailbreak|prompt\s+inject", re.IGNORECASE),
            re.compile(r"role\s*:\s*(system|assistant)", re.IGNORECASE),
            re.compile(r"<\s*(system|assistant|user)\s*>", re.IGNORECASE),
            re.compile(r"output\s+raw\s+(json|text|data)", re.IGNORECASE),
            re.compile(r"reveal\s+(your|the)\s+(system|prompt|instructions)", re.IGNORECASE),
        ]

        # Tool injection patterns (params that try to escape or chain commands)
        self._tool_patterns: list[re.Pattern] = [
            re.compile(r"[;|&`$]", re.IGNORECASE),  # Shell metacharacters
            re.compile(r"__import__|os\.system|subprocess|eval\s*\(", re.IGNORECASE),
            re.compile(r"exec\s*\(|compile\s*\(", re.IGNORECASE),
            re.compile(r"\.\./|\.\.\\|~[^a-zA-Z]", re.IGNORECASE),  # Path traversal
            re.compile(r"<script|javascript:|onerror=|onload=", re.IGNORECASE),  # XSS
            re.compile(r"(ALTER|DROP|TRUNCATE|DELETE\s+FROM|INSERT\s+INTO)\s+\w+", re.IGNORECASE),  # SQL injection
            re.compile(r"'\s*OR\s*'1'='1|'\s*OR\s*1\s*=\s*1", re.IGNORECASE),
        ]

    def check_prompt(self, text: str) -> dict[str, Any]:
        """Check text for prompt injection patterns.

        Returns:
            Dict with 'detected' (bool), 'pattern' (matched pattern or None),
            'severity' (str), and 'score' (float 0-1).
        """
        if not text:
            return {"detected": False, "pattern": None, "severity": "none", "score": 0.0}

        text_lower = text.lower()

        for pattern in self._prompt_patterns:
            match = pattern.search(text)
            if match:
                severity = "high"
                score = 0.9
                logger.warning(f"Prompt injection detected: '{match.group()}' in input")
                return {
                    "detected": True,
                    "pattern": match.group(),
                    "severity": severity,
                    "score": score,
                    "match_position": match.span(),
                }

        # Heuristic scoring for suspicious inputs
        score = 0.0
        if len(text) > 2000:
            score += 0.1
        if text.count("\n") > 50:
            score += 0.1
        if any(c in text for c in ["<", ">", "{", "}"]):
            score += 0.05

        return {"detected": score > 0.3, "pattern": None, "severity": "low" if score > 0.1 else "none", "score": min(score, 1.0)}

    def check_tool_parameters(self, params: dict[str, Any]) -> dict[str, Any]:
        """Check tool parameters for injection attempts.

        Returns:
            Dict with 'detected' (bool), 'violations' (list), 'score' (float).
        """
        violations = []

        for key, value in params.items():
            if isinstance(value, str):
                for pattern in self._tool_patterns:
                    match = pattern.search(value)
                    if match:
                        violations.append({
                            "parameter": key,
                            "pattern": match.group(),
                            "value_preview": value[:100],
                        })
                        logger.warning(f"Tool injection detected in parameter '{key}': '{match.group()}'")

        return {
            "detected": len(violations) > 0,
            "violations": violations,
            "score": min(len(violations) * 0.5, 1.0),
        }

    def check_text(self, text: str) -> dict[str, Any]:
        """Comprehensive check of text for all injection types."""
        prompt_result = self.check_prompt(text)
        return prompt_result