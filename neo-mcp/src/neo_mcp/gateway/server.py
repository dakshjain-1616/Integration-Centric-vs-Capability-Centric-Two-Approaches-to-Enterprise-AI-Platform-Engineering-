"""MCP Gateway Server — FastAPI/Starlette ASGI application."""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import AuthResult, get_auth_provider
from .registry import (
    RegisteredServer,
    ResourceRegistration,
    ServerRegistry,
    ServerStatus,
    ToolRegistration,
)
from .router import GatewayRouter

logger = logging.getLogger("neo_mcp.gateway")


class McpGateway:
    """Central MCP Gateway that proxies to upstream MCP servers."""

    def __init__(self) -> None:
        self.registry = ServerRegistry()
        self.auth = get_auth_provider()
        self.router = GatewayRouter(self.registry)
        self.app: FastAPI | None = None

    def build_app(self) -> FastAPI:
        """Build and return the FastAPI application."""
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # Startup: discover tools from registered servers
            logger.info("MCP Gateway starting up...")
            await self.router.fetch_all_server_tools()
            yield
            # Shutdown
            await self.router.close()
            logger.info("MCP Gateway shut down.")

        app = FastAPI(
            title="Neo-MCP Gateway",
            version="1.0.0",
            description="Enterprise MCP Gateway for AI Agent Platform",
            lifespan=lifespan,
        )

        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        # ---- Health ----
        @app.get("/health")
        async def health():
            stats = self.registry.get_stats()
            return {
                "status": "healthy",
                "version": "1.0.0",
                "uptime_seconds": time.time(),
                "servers": stats.total_servers,
                "active_servers": stats.active_servers,
                "tools": stats.total_tools,
            }

        # ---- Auth helper ----
        def _check_auth(request: Request) -> AuthResult:
            token = request.headers.get("Authorization", "").replace("Bearer ", "")
            if not token:
                token = request.headers.get("X-API-Key", "")
            result = self.auth.authenticate(token)
            if not result.authenticated:
                raise HTTPException(status_code=401, detail=result.error or "Unauthorized")
            return result

        # ---- Server Registration ----
        @app.post("/api/servers/register")
        async def register_server(server: RegisteredServer, request: Request):
            _check_auth(request)
            registered = self.registry.register_server(server)

            # Discover tools from the newly registered server
            tools = await self.router.fetch_server_tools(server)
            if tools:
                self.registry.register_tools(registered.id, tools)

            return {
                "status": "registered",
                "server_id": registered.id,
                "server_name": registered.name,
                "tools_discovered": len(tools),
            }

        @app.get("/api/servers")
        async def list_servers(
            request: Request,
            status: str | None = None,
            tag: str | None = None,
        ):
            _check_auth(request)
            status_filter = ServerStatus(status) if status else None
            servers = self.registry.list_servers(status=status_filter, tag=tag)
            return {"servers": [s.model_dump() for s in servers]}

        @app.get("/api/servers/{server_id}")
        async def get_server(server_id: str, request: Request):
            _check_auth(request)
            server = self.registry.get_server(server_id)
            if not server:
                raise HTTPException(status_code=404, detail="Server not found")
            return server.model_dump()

        @app.delete("/api/servers/{server_id}")
        async def delete_server(server_id: str, request: Request):
            _check_auth(request)
            self.registry.unregister_server(server_id)
            return {"status": "deleted"}

        @app.get("/api/servers/{server_id}/tools")
        async def list_server_tools(server_id: str, request: Request):
            _check_auth(request)
            tools = self.registry.get_tools(server_id)
            return {"tools": [t.model_dump() for t in tools]}

        # ---- Tool Discovery & Invocation ----
        @app.get("/api/tools")
        async def list_all_tools(request: Request):
            _check_auth(request)
            tools = self.registry.get_tools()
            return {"tools": [t.model_dump() for t in tools]}

        @app.get("/api/tools/search")
        async def search_tools(q: str, request: Request):
            _check_auth(request)
            keywords = q.split(",") if q else []
            tools = self.registry.find_tools_by_capability(keywords)
            return {"tools": [t.model_dump() for t in tools]}

        @app.post("/api/tools/call")
        async def call_tool(
            request: Request,
            body: dict[str, Any],
        ):
            _check_auth(request)
            tool_name = body.get("name", "")
            arguments = body.get("arguments", {})
            server_id = body.get("server_id")

            result = await self.router.call_tool(
                tool_name=tool_name,
                arguments=arguments,
                server_id=server_id,
            )
            return result

        # ---- Gateway Stats ----
        @app.get("/api/stats")
        async def gateway_stats(request: Request):
            _check_auth(request)
            return self.registry.get_stats().model_dump()

        # ---- Health Checks ----
        @app.post("/api/health/check-all")
        async def check_all_servers(request: Request):
            _check_auth(request)
            results = []
            for server in self.registry.list_servers():
                result = await self.router.health_check_server(server)
                results.append(result)
            return {"results": results}

        self.app = app
        return app


# Global gateway instance
_gateway: McpGateway | None = None


def get_gateway() -> McpGateway:
    """Get or create the global gateway instance."""
    global _gateway
    if _gateway is None:
        _gateway = McpGateway()
    return _gateway


def create_app() -> FastAPI:
    """Create and return a configured FastAPI app for the gateway."""
    gateway = get_gateway()
    return gateway.build_app()