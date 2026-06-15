"""Server registry and metadata store for MCP Gateway."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ServerStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DEGRADED = "degraded"
    UNREACHABLE = "unreachable"


class ServerCapability(str, Enum):
    TOOLS = "tools"
    RESOURCES = "resources"
    PROMPTS = "prompts"
    LOGGING = "logging"
    STREAMABLE_HTTP = "streamable_http"


class RegisteredServer(BaseModel):
    """Represents an MCP server registered with the gateway."""
    id: str = Field(default_factory=lambda: f"srv_{uuid.uuid4().hex[:12]}")
    name: str
    version: str = "1.0.0"
    description: str = ""
    base_url: str
    transport: str = "streamable-http"
    status: ServerStatus = ServerStatus.ACTIVE
    capabilities: list[ServerCapability] = Field(default_factory=lambda: [ServerCapability.TOOLS])
    metadata: dict[str, Any] = Field(default_factory=dict)
    requires_auth: bool = False
    auth_token: str | None = None
    registered_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_heartbeat: str | None = None
    tags: list[str] = Field(default_factory=list)
    owner: str = "admin"
    tool_count: int = 0

    model_config = {"extra": "allow"}


class ToolRegistration(BaseModel):
    """Registered tool metadata from an MCP server."""
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)
    server_id: str = ""
    server_name: str = ""
    permissions_required: list[str] = Field(default_factory=list)
    requires_approval: bool = False
    rate_limit: int = 100
    cost_credits: float = 1.0


class ResourceRegistration(BaseModel):
    """Registered resource from an MCP server."""
    uri: str
    name: str
    description: str = ""
    mime_type: str = "application/json"
    server_id: str = ""
    server_name: str = ""


class RegistryStats(BaseModel):
    """Registry statistics."""
    total_servers: int = 0
    total_tools: int = 0
    total_resources: int = 0
    active_servers: int = 0
    tools_by_server: dict[str, int] = Field(default_factory=dict)
    servers_by_tag: dict[str, int] = Field(default_factory=dict)


class ServerRegistry:
    """In-memory registry of MCP servers, tools, and resources."""

    def __init__(self) -> None:
        self._servers: dict[str, RegisteredServer] = {}
        self._tools: dict[str, list[ToolRegistration]] = {}
        self._resources: dict[str, list[ResourceRegistration]] = {}

    # ---- Server Management ----

    def register_server(self, server: RegisteredServer) -> RegisteredServer:
        """Register a new MCP server or update existing."""
        existing = self.get_by_name(server.name)
        if existing:
            server.id = existing.id
            server.registered_at = existing.registered_at
        self._servers[server.id] = server
        return server

    def unregister_server(self, server_id: str) -> bool:
        """Remove a server and its tools/resources."""
        self._servers.pop(server_id, None)
        self._tools.pop(server_id, None)
        self._resources.pop(server_id, None)
        return True

    def get_server(self, server_id: str) -> RegisteredServer | None:
        return self._servers.get(server_id)

    def get_by_name(self, name: str) -> RegisteredServer | None:
        for s in self._servers.values():
            if s.name == name:
                return s
        return None

    def list_servers(
        self,
        status: ServerStatus | None = None,
        tag: str | None = None,
        capability: ServerCapability | None = None,
    ) -> list[RegisteredServer]:
        results = list(self._servers.values())
        if status:
            results = [s for s in results if s.status == status]
        if tag:
            results = [s for s in results if tag in s.tags]
        if capability:
            results = [s for s in results if capability in s.capabilities]
        return results

    def update_status(self, server_id: str, status: ServerStatus) -> None:
        if server_id in self._servers:
            self._servers[server_id].status = status
            self._servers[server_id].last_heartbeat = datetime.now(timezone.utc).isoformat()

    # ---- Tool Management ----

    def register_tools(self, server_id: str, tools: list[ToolRegistration]) -> None:
        self._tools[server_id] = tools
        server = self._servers.get(server_id)
        if server:
            server.tool_count = len(tools)

    def get_tools(self, server_id: str | None = None) -> list[ToolRegistration]:
        if server_id:
            return self._tools.get(server_id, [])
        all_tools: list[ToolRegistration] = []
        for tools in self._tools.values():
            all_tools.extend(tools)
        return all_tools

    def find_tools_by_name(self, name: str) -> list[ToolRegistration]:
        results = []
        for tools in self._tools.values():
            for t in tools:
                if t.name == name:
                    results.append(t)
        return results

    def find_tools_by_capability(self, keywords: list[str]) -> list[ToolRegistration]:
        results = []
        for tools in self._tools.values():
            for t in tools:
                desc_lower = t.description.lower()
                if any(k.lower() in desc_lower or k.lower() in t.name.lower() for k in keywords):
                    results.append(t)
        return results

    # ---- Resource Management ----

    def register_resources(self, server_id: str, resources: list[ResourceRegistration]) -> None:
        self._resources[server_id] = resources

    def get_resources(self, server_id: str | None = None) -> list[ResourceRegistration]:
        if server_id:
            return self._resources.get(server_id, [])
        all_resources: list[ResourceRegistration] = []
        for res in self._resources.values():
            all_resources.extend(res)
        return all_resources

    # ---- Stats ----

    def get_stats(self) -> RegistryStats:
        active = sum(1 for s in self._servers.values() if s.status == ServerStatus.ACTIVE)
        tools_by_server = {sid: len(tools) for sid, tools in self._tools.items()}
        servers_by_tag: dict[str, int] = {}
        for s in self._servers.values():
            for tag in s.tags:
                servers_by_tag[tag] = servers_by_tag.get(tag, 0) + 1
        return RegistryStats(
            total_servers=len(self._servers),
            total_tools=sum(len(t) for t in self._tools.values()),
            total_resources=sum(len(r) for r in self._resources.values()),
            active_servers=active,
            tools_by_server=tools_by_server,
            servers_by_tag=servers_by_tag,
        )

    # ---- Convenience Methods ----

    def add_server(self, name: str, url: str, description: str = "") -> RegisteredServer:
        """Convenience: create and register a server in one call."""
        server = RegisteredServer(name=name, base_url=url, description=description)
        return self.register_server(server)

    def remove_server(self, server_id: str) -> bool:
        """Convenience: remove a server by ID (alias for unregister_server)."""
        return self.unregister_server(server_id)

    def get_server_status(self, server_id: str) -> ServerStatus | None:
        """Convenience: get the status of a server by ID."""
        server = self.get_server(server_id)
        if server:
            return server.status
        return None

    def list_all_tools(self, server_id: str | None = None) -> list[ToolRegistration]:
        """Convenience: list all tools, optionally filtered by server_id (alias for get_tools)."""
        return self.get_tools(server_id)

    def list_tools(self, server_id: str) -> list[ToolRegistration]:
        """Alias for get_tools with a specific server_id."""
        return self.get_tools(server_id)

    def clear(self) -> None:
        self._servers.clear()
        self._tools.clear()
        self._resources.clear()