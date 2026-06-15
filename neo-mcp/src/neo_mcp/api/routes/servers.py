"""Server management API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ...gateway.registry import RegisteredServer, ServerStatus

router = APIRouter(prefix="/api/v1/servers", tags=["servers"])


def _get_registry(request: Request):
    """Get the server registry from app state."""
    return request.app.state.registry


@router.get("")
async def list_servers(request: Request) -> dict[str, list[dict[str, Any]]]:
    """List all registered MCP servers."""
    registry = _get_registry(request)
    servers = registry.list_servers()
    return {"servers": servers}


@router.post("/register")
async def register_server(
    request: Request,
    name: str,
    url: str,
    description: str = "",
    version: str = "1.0.0",
) -> dict[str, Any]:
    """Register a new MCP server with the gateway."""
    registry = _get_registry(request)
    server = registry.add_server(name, url, description)
    if hasattr(request.app.state, "metrics") and request.app.state.metrics:
        request.app.state.metrics.increment("server_registrations")
    return {"server": server.model_dump() if hasattr(server, "model_dump") else server}


@router.get("/{server_id}")
async def get_server(request: Request, server_id: str) -> dict[str, Any]:
    """Get details of a registered server."""
    registry = _get_registry(request)
    server = registry.get_server(server_id)
    if not server:
        raise HTTPException(status_code=404, detail=f"Server '{server_id}' not found")
    return {"server": server.model_dump() if hasattr(server, "model_dump") else server}


@router.get("/{server_id}/health")
async def server_health(request: Request, server_id: str) -> dict[str, Any]:
    """Get health status of a registered server."""
    registry = _get_registry(request)
    server = registry.get_server(server_id)
    if not server:
        raise HTTPException(status_code=404, detail=f"Server '{server_id}' not found")

    status = registry.get_server_status(server_id)
    return {
        "server_id": server_id,
        "status": status.value if hasattr(status, "value") else status,
        "healthy": status == ServerStatus.ACTIVE,
    }


@router.delete("/{server_id}")
async def unregister_server(request: Request, server_id: str) -> dict[str, Any]:
    """Unregister an MCP server."""
    registry = _get_registry(request)
    removed = registry.remove_server(server_id)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Server '{server_id}' not found")
    return {"status": "removed", "server_id": server_id}


@router.get("/{server_id}/tools")
async def list_server_tools(request: Request, server_id: str) -> dict[str, Any]:
    """List tools provided by a registered server."""
    registry = _get_registry(request)
    tools = registry.list_tools(server_id)
    return {"server_id": server_id, "tools": tools}