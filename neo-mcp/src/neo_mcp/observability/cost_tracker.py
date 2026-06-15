"""Cost tracking per tool call and per workflow."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CostEntry:
    """A single cost record for a tool call or operation."""
    operation: str = ""
    server: str = ""
    cost: float = 0.0
    token_count: int = 0
    duration_ms: float = 0.0
    timestamp: float = field(default_factory=time.time)
    tags: dict[str, str] = field(default_factory=dict)


class CostTracker:
    """Tracks costs across tool calls, workflows, and agents."""

    def __init__(self) -> None:
        self._entries: list[CostEntry] = []
        self._budgets: dict[str, float] = {}  # budget_name -> limit

    def record(self, operation: str, server: str, cost: float, token_count: int = 0, duration_ms: float = 0.0, tags: dict[str, str] | None = None) -> CostEntry:
        """Record a cost entry."""
        entry = CostEntry(
            operation=operation,
            server=server,
            cost=cost,
            token_count=token_count,
            duration_ms=duration_ms,
            tags=tags or {},
        )
        self._entries.append(entry)
        return entry

    def get_total_cost(self, since: float | None = None) -> float:
        """Get total cost across all entries, optionally filtered by time."""
        if since is None:
            return sum(e.cost for e in self._entries)
        return sum(e.cost for e in self._entries if e.timestamp >= since)

    def get_cost_by_server(self) -> dict[str, float]:
        """Get cost broken down by server."""
        costs: dict[str, float] = {}
        for entry in self._entries:
            costs[entry.server] = costs.get(entry.server, 0.0) + entry.cost
        return costs

    def get_cost_by_operation(self) -> dict[str, float]:
        """Get cost broken down by operation type."""
        costs: dict[str, float] = {}
        for entry in self._entries:
            costs[entry.operation] = costs.get(entry.operation, 0.0) + entry.cost
        return costs

    def set_budget(self, name: str, limit: float) -> None:
        """Set a budget limit."""
        self._budgets[name] = limit

    def check_budget(self, name: str) -> dict[str, Any]:
        """Check budget status."""
        limit = self._budgets.get(name, float("inf"))
        # Simple budget check: total cost across all entries
        total = self.get_total_cost()
        return {
            "budget_name": name,
            "limit": limit,
            "spent": total,
            "remaining": max(0.0, limit - total),
            "exceeded": total > limit,
        }

    def summary(self) -> dict[str, Any]:
        """Get a cost summary."""
        total = self.get_total_cost()
        return {
            "total_cost": round(total, 4),
            "total_operations": len(self._entries),
            "by_server": {k: round(v, 4) for k, v in self.get_cost_by_server().items()},
            "by_operation": {k: round(v, 4) for k, v in self.get_cost_by_operation().items()},
        }