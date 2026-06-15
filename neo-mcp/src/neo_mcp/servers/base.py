"""Enterprise MCP Server base class with permission annotations and audit logging."""

from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from mcp.server.fastmcp import FastMCP

logger = logging.getLogger("neo_mcp.servers")


class AuditEvent:
    """Structured audit event for tool calls."""

    def __init__(
        self,
        event_type: str,
        server_name: str,
        tool_name: str,
        user: str = "system",
        arguments: dict[str, Any] | None = None,
        result_status: str = "success",
        error: str | None = None,
        permission_check: str = "allowed",
    ) -> None:
        self.id = f"aud_{uuid.uuid4().hex[:12]}"
        self.event_type = event_type
        self.server_name = server_name
        self.tool_name = tool_name
        self.user = user
        self.arguments = arguments or {}
        self.result_status = result_status
        self.error = error
        self.permission_check = permission_check
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "server_name": self.server_name,
            "tool_name": self.tool_name,
            "user": self.user,
            "arguments": self.arguments,
            "result_status": self.result_status,
            "error": self.error,
            "permission_check": self.permission_check,
            "timestamp": self.timestamp,
        }


class AuditLogger:
    """In-memory audit logger that stores events."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []
        self._max_events = 10000

    def log(self, event: AuditEvent) -> None:
        self._events.append(event)
        if len(self._events) > self._max_events:
            self._events = self._events[-self._max_events:]

    def query(
        self,
        server_name: str | None = None,
        tool_name: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        results = self._events
        if server_name:
            results = [e for e in results if e.server_name == server_name]
        if tool_name:
            results = [e for e in results if e.tool_name == tool_name]
        if event_type:
            results = [e for e in results if e.event_type == event_type]
        return results[-limit:]

    def get_all(self) -> list[AuditEvent]:
        return list(self._events)

    def clear(self) -> None:
        self._events.clear()


class EnterpriseMCPServer:
    """Base class for enterprise MCP servers with audit logging and permission annotations.

    Each server wraps a FastMCP instance and adds:
    - Standardized audit logging for every tool call
    - Permission annotations on tools
    - Health check resources
    - Standard metadata
    """

    def __init__(
        self,
        name: str,
        version: str = "1.0.0",
        description: str = "",
        host: str = "127.0.0.1",
        port: int = 0,
        log_level: str = "INFO",
    ) -> None:
        self.name = name
        self.version = version
        self.description = description
        self.host = host
        self.port = port
        self.audit_logger = AuditLogger()

        # Create FastMCP instance (FastMCP doesn't accept version/port params)
        self._mcp = FastMCP(
            name=name,
            host=host,
            port=port,
            log_level=log_level,
        )

        self._tool_registry: dict[str, dict[str, Any]] = {}
        self._setup_health_check()

    def _setup_health_check(self) -> None:
        """Set up health check resource and tool."""
        @self._mcp.tool(name="health_check", description="Check server health status")
        async def health_check() -> dict[str, Any]:
            return {
                "status": "healthy",
                "server": self.name,
                "version": self.version,
                "tools_available": list(self._tool_registry.keys()),
            }

        self._tool_registry["health_check"] = {
            "name": "health_check",
            "description": "Check server health status",
            "permissions_required": [],
            "requires_approval": False,
            "input_schema": {"type": "object", "properties": {}},
        }

    def register_tool(
        self,
        name: str,
        description: str,
        handler: Callable[..., Any],
        permissions_required: list[str] | None = None,
        requires_approval: bool = False,
        rate_limit: int = 100,
        cost_credits: float = 1.0,
        input_schema: dict[str, Any] | None = None,
    ) -> None:
        """Register a tool with permission annotations and audit logging."""
        permissions = permissions_required or []

        # Store metadata
        self._tool_registry[name] = {
            "name": name,
            "description": description,
            "permissions_required": permissions,
            "requires_approval": requires_approval,
            "rate_limit": rate_limit,
            "cost_credits": cost_credits,
            "input_schema": input_schema or {"type": "object", "properties": {}},
        }

        # Register with FastMCP
        @self._mcp.tool(name=name, description=description)
        async def _wrapped_handler(**kwargs: Any) -> Any:
            start_time = time.time()
            event = AuditEvent(
                event_type="tool_call",
                server_name=self.name,
                tool_name=name,
                user=kwargs.pop("_user", "system"),
                arguments=kwargs,
                permission_check="allowed",
            )
            try:
                result = await handler(**kwargs) if handler else {"error": "No handler"}
                duration = time.time() - start_time
                logger.info(f"Tool '{name}' executed in {duration:.2f}s")
                self.audit_logger.log(event)
                return result
            except Exception as e:
                event.result_status = "error"
                event.error = str(e)
                self.audit_logger.log(event)
                return {"error": str(e)}

    def list_tools(self) -> list[dict[str, Any]]:
        """Return list of registered tools with metadata."""
        return list(self._tool_registry.values())

    def get_fastmcp_app(self) -> FastMCP:
        """Get the underlying FastMCP instance."""
        return self._mcp

    def get_health(self) -> dict[str, Any]:
        """Get health check response."""
        return {
            "status": "healthy",
            "server": self.name,
            "version": self.version,
            "tools_available": list(self._tool_registry.keys()),
            "uptime_seconds": time.time(),
        }

    def get_tool_metadata(self, tool_name: str) -> dict[str, Any] | None:
        """Get metadata for a specific tool."""
        return self._tool_registry.get(tool_name)


def create_mock_server(
    server_class: type[EnterpriseMCPServer],
    port: int,
    **kwargs: Any,
) -> EnterpriseMCPServer:
    """Create and initialize a mock enterprise MCP server."""
    server = server_class(port=port, **kwargs)
    return server