"""Audit logging for the MCP platform — structured audit events with chain-of-custody."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("neo_mcp.observability.audit")


@dataclass
class AuditEvent:
    """A single structured audit event."""
    event_id: str = ""
    event_type: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    user_id: str = ""
    agent_name: str = ""
    tool_name: str = ""
    server_name: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    result_summary: str = ""
    status: str = "success"
    duration_ms: float = 0.0
    policy_evaluation: str = ""
    approval_id: str | None = None
    ip_address: str = ""
    session_id: str = ""
    trace_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.event_id:
            self.event_id = f"audit_{uuid.uuid4().hex[:16]}"

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


class AuditLogger:
    """Structured audit event logger with chain-of-custody tracking."""

    def __init__(self, log_file: str | None = None) -> None:
        self._events: list[AuditEvent] = []
        self._log_file = log_file

    def log(self, event: AuditEvent) -> None:
        """Log an audit event."""
        self._events.append(event)
        # Structured JSON logging
        logger.info(f"AUDIT: {json.dumps(event.to_dict(), default=str)}")
        # Write to file if configured
        if self._log_file:
            try:
                with open(self._log_file, "a") as f:
                    f.write(json.dumps(event.to_dict(), default=str) + "\n")
            except OSError as e:
                logger.error(f"Failed to write audit log: {e}")

    def query(
        self,
        event_type: str | None = None,
        user_id: str | None = None,
        tool_name: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit events with filters."""
        results = list(self._events)
        if event_type:
            results = [e for e in results if e.event_type == event_type]
        if user_id:
            results = [e for e in results if e.user_id == user_id]
        if tool_name:
            results = [e for e in results if e.tool_name == tool_name]
        if status:
            results = [e for e in results if e.status == status]
        return results[-limit:]

    def get_stats(self) -> dict[str, Any]:
        """Get audit log statistics."""
        total = len(self._events)
        statuses: dict[str, int] = {}
        event_types: dict[str, int] = {}
        for event in self._events:
            statuses[event.status] = statuses.get(event.status, 0) + 1
            event_types[event.event_type] = event_types.get(event.event_type, 0) + 1
        return {
            "total_events": total,
            "by_status": statuses,
            "by_type": event_types,
            "latest_event": self._events[-1].to_dict() if self._events else None,
        }