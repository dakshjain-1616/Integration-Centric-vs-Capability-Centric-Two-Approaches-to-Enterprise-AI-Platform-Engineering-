"""Health check system for MCP servers and platform components."""

from __future__ import annotations

import logging
import time
from typing import Any

logger = logging.getLogger("neo_mcp.reliability.health")


class HealthChecker:
    """Health check system for servers and platform components."""

    def __init__(self) -> None:
        self._checks: dict[str, dict[str, Any]] = {}

    def register_check(self, name: str, check_fn) -> None:
        """Register a health check function."""
        self._checks[name] = {"fn": check_fn, "last_result": None, "last_checked": 0.0}

    async def run_check(self, name: str) -> dict[str, Any]:
        """Run a specific health check."""
        check = self._checks.get(name)
        if not check:
            return {"name": name, "status": "unknown", "error": "No check registered"}

        try:
            result = await check["fn"]() if hasattr(check["fn"], '__call__') else check["fn"]
            status = "healthy" if result else "unhealthy"
            check["last_result"] = result
            check["last_checked"] = time.time()
            return {"name": name, "status": status, "details": result}
        except Exception as e:
            check["last_result"] = None
            check["last_checked"] = time.time()
            logger.warning(f"Health check '{name}' failed: {e}")
            return {"name": name, "status": "unhealthy", "error": str(e)}

    async def run_all(self) -> list[dict[str, Any]]:
        results = []
        for name in self._checks:
            result = await self.run_check(name)
            results.append(result)
        return results

    def get_summary(self) -> dict[str, Any]:
        healthy = sum(1 for c in self._checks.values() if c["last_result"] is not None)
        return {
            "total_checks": len(self._checks),
            "healthy": healthy,
            "unhealthy": len(self._checks) - healthy,
        }