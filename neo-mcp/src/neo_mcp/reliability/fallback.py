"""Fallback responses for unavailable MCP servers."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("neo_mcp.reliability.fallback")


class FallbackHandler:
    """Provides fallback responses when MCP servers are unavailable."""

    def __init__(self) -> None:
        self._fallbacks: dict[str, dict[str, Any]] = {}

    def register_fallback(self, server_name: str, tool_name: str, fallback_response: dict[str, Any]) -> None:
        """Register a fallback response for a specific tool."""
        key = f"{server_name}:{tool_name}"
        self._fallbacks[key] = fallback_response
        logger.info(f"Registered fallback for {key}")

    def get_fallback(self, server_name: str, tool_name: str) -> dict[str, Any] | None:
        """Get fallback response for a tool if registered."""
        key = f"{server_name}:{tool_name}"
        generic_key = f"{server_name}:*"
        return self._fallbacks.get(key) or self._fallbacks.get(generic_key)

    async def with_fallback(self, primary: Any, fallback: Any) -> dict[str, Any]:
        """Execute primary call with fallback on failure.

        Args:
            primary: Async callable to try first
            fallback: Sync or async callable to use on failure

        Returns:
            Result from primary or fallback
        """
        try:
            if callable(primary):
                result = await primary()
                return result
            return await primary
        except Exception as e:
            logger.warning(f"Primary call failed, using fallback: {e}")
            if callable(fallback):
                try:
                    result = await fallback()
                    return result
                except TypeError:
                    result = fallback()
                    return result
            return fallback

    def create_stale_context_fallback(self, tool_name: str, last_known_data: dict[str, Any]) -> dict[str, Any]:
        """Create a fallback response using last known good data with staleness warning."""
        return {
            "data": last_known_data,
            "warning": "⚠️ This data may be stale — server was unavailable. Last known values shown.",
            "stale": True,
        }