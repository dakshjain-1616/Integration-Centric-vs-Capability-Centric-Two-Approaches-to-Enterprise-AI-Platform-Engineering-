"""MCP Gateway request routing and proxying to upstream servers."""

from __future__ import annotations

import json
import logging
import time
from typing import Any
from urllib.parse import urljoin

import httpx

from .registry import (
    RegisteredServer,
    ServerRegistry,
    ServerStatus,
    ToolRegistration,
)

logger = logging.getLogger("neo_mcp.gateway.router")


class GatewayRouter:
    """Routes tool calls to the appropriate upstream MCP server."""

    def __init__(self, registry: ServerRegistry, http_timeout: float = 30.0) -> None:
        self._registry = registry
        self._timeout = http_timeout
        self._client = httpx.AsyncClient(timeout=http_timeout, verify=False)

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        server_id: str | None = None,
    ) -> dict[str, Any]:
        """Route a tool call to the appropriate server."""
        tools = self._registry.find_tools_by_name(tool_name) if not server_id else []
        if server_id:
            tools = [t for t in self._registry.get_tools(server_id) if t.name == tool_name]

        if not tools:
            # Search all servers
            tools = []
            for srv in self._registry.list_servers(status=ServerStatus.ACTIVE):
                for t in self._registry.get_tools(srv.id):
                    if t.name == tool_name:
                        tools.append(t)
                        break

        if not tools:
            return {"error": f"Tool '{tool_name}' not found on any active server"}

        tool = tools[0]
        server = self._registry.get_server(tool.server_id)
        if not server:
            return {"error": f"Server for tool '{tool_name}' not found"}

        return await self._proxy_call(server, tool_name, arguments or {})

    async def _proxy_call(
        self,
        server: RegisteredServer,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Proxy a tool call to an upstream MCP server."""
        base_url = server.base_url.rstrip("/")
        url = f"{base_url}/tools/call"

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if server.auth_token:
            headers["Authorization"] = f"Bearer {server.auth_token}"

        payload = {
            "name": tool_name,
            "arguments": arguments,
        }

        try:
            resp = await self._client.post(url, json=payload, headers=headers)
            if resp.status_code >= 400:
                return {
                    "error": f"Server returned {resp.status_code}",
                    "details": resp.text,
                }
            return resp.json()
        except httpx.TimeoutException:
            return {"error": f"Timeout calling tool '{tool_name}' on {server.name}"}
        except Exception as e:
            return {"error": f"Error calling tool '{tool_name}': {e!s}"}

    async def list_tools(
        self,
        server_id: str | None = None,
    ) -> list[ToolRegistration]:
        """List all available tools, optionally filtered by server."""
        return self._registry.get_tools(server_id)

    async def fetch_server_tools(self, server: RegisteredServer) -> list[ToolRegistration]:
        """Discover tools from an upstream server via its list_tools endpoint."""
        base_url = server.base_url.rstrip("/")
        url = f"{base_url}/tools/list"

        headers = {"Accept": "application/json"}
        if server.auth_token:
            headers["Authorization"] = f"Bearer {server.auth_token}"

        try:
            resp = await self._client.get(url, headers=headers)
            if resp.status_code != 200:
                logger.warning(f"Failed to fetch tools from {server.name}: {resp.status_code}")
                return []

            data = resp.json()
            tools_raw = data if isinstance(data, list) else data.get("tools", data.get("result", []))

            tools = []
            for t in tools_raw:
                if isinstance(t, dict) and "name" in t:
                    tools.append(ToolRegistration(
                        name=t["name"],
                        description=t.get("description", ""),
                        input_schema=t.get("inputSchema", t.get("input_schema", {})),
                        server_id=server.id,
                        server_name=server.name,
                        permissions_required=t.get("permissions_required", []),
                        requires_approval=t.get("requires_approval", False),
                    ))
            return tools
        except Exception as e:
            logger.error(f"Error fetching tools from {server.name}: {e}")
            return []

    async def fetch_all_server_tools(self) -> None:
        """Discover and register tools from all active servers."""
        for server in self._registry.list_servers(status=ServerStatus.ACTIVE):
            tools = await self.fetch_server_tools(server)
            if tools:
                self._registry.register_tools(server.id, tools)
                logger.info(f"Registered {len(tools)} tools from {server.name}")

    async def health_check_server(self, server: RegisteredServer) -> dict[str, Any]:
        """Check health of an upstream server."""
        base_url = server.base_url.rstrip("/")
        url = f"{base_url}/health"

        headers = {"Accept": "application/json"}
        if server.auth_token:
            headers["Authorization"] = f"Bearer {server.auth_token}"

        try:
            resp = await self._client.get(url, headers=headers, timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                # Update status based on health
                status = data.get("status", "active")
                self._registry.update_status(
                    server.id,
                    ServerStatus.ACTIVE if status == "healthy" else ServerStatus.DEGRADED,
                )
                return {"server": server.name, "status": "healthy", "details": data}
            else:
                self._registry.update_status(server.id, ServerStatus.DEGRADED)
                return {"server": server.name, "status": "degraded", "code": resp.status_code}
        except Exception:
            self._registry.update_status(server.id, ServerStatus.UNREACHABLE)
            return {"server": server.name, "status": "unreachable"}

    async def close(self) -> None:
        await self._client.aclose()