"""Confluence MCP Server with mock enterprise data and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_SPACES = [
    {"key": "PHOENIX", "name": "Project Phoenix", "description": "Documentation and specs for the Phoenix platform migration", "homepage": "PHOENIX-Home"},
    {"key": "ENG", "name": "Engineering", "description": "Engineering team documentation and standards", "homepage": "ENG-Home"},
    {"key": "OPS", "name": "Operations", "description": "Operations runbooks and infrastructure docs", "homepage": "OPS-Home"},
    {"key": "DESIGN", "name": "Architecture Decisions", "description": "Architecture Decision Records (ADRs)", "homepage": "DESIGN-Home"},
]

MOCK_PAGES = [
    {"id": "P001", "title": "Phoenix Platform Architecture Overview", "space": "PHOENIX", "author": "alice.chen", "version": 3, "created": "2025-01-10", "updated": "2025-03-15", "status": "current", "content": "# Phoenix Platform Architecture\n\n## Overview\nProject Phoenix is our next-generation customer platform built on a microservices architecture.\n\n## Key Components\n- **Auth Service**: OAuth 2.1 based authentication (Go)\n- **API Gateway**: Rate-limited API gateway (Rust)\n- **Customer Data Service**: CQRS with event sourcing (Python)\n- **Frontend**: React SPA (TypeScript)\n\n## Migration Strategy\nWe are migrating from a monolith to microservices in phases:\n1. Phase 1: Extract auth service (in progress)\n2. Phase 2: Extract customer data tier (planned)\n3. Phase 3: Decompose remaining monolith\n\n## Timeline\nTarget completion: Q2 2025"},
    {"id": "P002", "title": "Sprint 3 Planning Notes", "space": "PHOENIX", "author": "alice.chen", "version": 1, "created": "2025-03-10", "updated": "2025-03-10", "status": "current", "content": "# Sprint 3 Planning\n\n**Dates**: March 10 - March 24\n\n## Goals\n1. Complete auth service migration (PHOENIX-101)\n2. Begin database schema migration (PHOENIX-102)\n3. Configure API gateway rate limiting (PHOENIX-103)\n\n## Blockers\n- Load testing blocked on dev environment (PHOENIX-104)\n- Need ops to provision k8s cluster\n\n## Team\n- Alice Chen - Auth service\n- Bob Smith - Database migration\n- Eve Johnson - API gateway\n- Frank Lee - Load testing (blocked)\n- Grace Kim - Documentation"},
    {"id": "P003", "title": "Architecture Decision: Customer Data Tier", "space": "DESIGN", "author": "alice.chen", "version": 2, "created": "2025-02-20", "updated": "2025-03-18", "status": "current", "content": "# ADR-001: Customer Data Tier Architecture\n\n## Decision\nUse **CQRS with Event Sourcing** for the customer data tier.\n\n## Rationale\n- Need for different read/write optimizations\n- Audit trail requirements from compliance\n- Event-driven integration with downstream systems\n\n## Alternatives Considered\n1. Traditional CRUD - Rejected (poor audit support)\n2. Event Sourcing only - Rejected (read performance)\n3. **CQRS + Event Sourcing - Selected**\n\n## Impact\n- More complex than CRUD but provides required audit capabilities\n- Event store will use PostgreSQL with Debezium for CDC"},
    {"id": "P004", "title": "Load Testing Strategy", "space": "PHOENIX", "author": "frank.lee", "version": 1, "created": "2025-03-01", "updated": "2025-03-01", "status": "current", "content": "# Load Testing Strategy\n\n## Target: 50K concurrent users\n\n## Tools\n- k6 for load generation\n- Prometheus + Grafana for monitoring\n\n## Scenarios\n1. Normal load: 10K users\n2. Peak load: 30K users\n3. Stress test: 50K+ users\n\n## Infrastructure Required\n- Dedicated k8s namespace with autoscaling\n- Separate database replica for test isolation\n\n## Prerequisites\n- [ ] Dev environment provisioned (BLOCKED)"},
    {"id": "P005", "title": "Incident Response Runbook", "space": "OPS", "author": "david.wilson", "version": 5, "created": "2025-01-05", "updated": "2025-03-20", "status": "current", "content": "# Incident Response Runbook\n\n## Severity Levels\n- **SEV1**: Complete outage, critical data loss\n- **SEV2**: Partial outage, degraded performance\n- **SEV3**: Minor issue, no customer impact\n\n## Response Steps\n1. Acknowledge incident in #incidents channel\n2. Determine severity\n3. Assemble response team\n4. Mitigate (rollback, feature flag, scale up)\n5. Root cause analysis\n6. Implement permanent fix\n7. Post-mortem within 48 hours\n\n## Recent Incidents\n- 2025-03-21: Legacy auth service partial outage (SEV2)"},
    {"id": "P006", "title": "Engineering Standards", "space": "ENG", "author": "david.wilson", "version": 3, "created": "2025-01-01", "updated": "2025-03-01", "status": "current", "content": "# Engineering Standards\n\n## Code Review\n- All PRs require at least 2 approvals\n- Security-sensitive changes require security team review\n\n## Testing\n- Unit tests: 80%+ coverage\n- Integration tests for all API endpoints\n- Load tests for performance-critical paths\n\n## Deployment\n- Staging deployment before production\n- Canary deployments for new services\n- Feature flags for risky changes"},
]


class ConfluenceServer(EnterpriseMCPServer):
    """Enterprise Confluence MCP Server with mock data."""

    def __init__(self, port: int = 8004) -> None:
        super().__init__(
            name="confluence",
            version="1.0.0",
            description="Enterprise Confluence integration - documentation, wikis, and knowledge management",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    # --- Public API wrappers ---
    async def list_spaces(self) -> list[dict[str, Any]]:
        return await self._list_spaces()

    async def search_pages(self, query: str, space: str = "") -> list[dict[str, Any]]:
        return await self._search_pages(query=query, space=space)

    async def get_page(self, page_id: str) -> dict[str, Any] | None:
        return await self._get_page(page_id=page_id)

    def _register_tools(self) -> None:
        self.register_tool(
            name="search_pages",
            description="Search Confluence pages by title, content, or space.",
            handler=self._search_pages,
            permissions_required=["confluence:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "space": {"type": "string", "description": "Filter by space key"},
                },
                "required": ["query"],
            },
        )
        self.register_tool(
            name="get_page",
            description="Get the full content of a Confluence page by ID.",
            handler=self._get_page,
            permissions_required=["confluence:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "string", "description": "Page ID"},
                },
                "required": ["page_id"],
            },
        )
        self.register_tool(
            name="list_spaces",
            description="List all accessible Confluence spaces.",
            handler=self._list_spaces,
            permissions_required=["confluence:read"],
            input_schema={
                "type": "object",
                "properties": {},
            },
        )
        self.register_tool(
            name="get_page_children",
            description="List child pages of a given Confluence page.",
            handler=self._get_page_children,
            permissions_required=["confluence:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "string", "description": "Parent page ID"},
                },
                "required": ["page_id"],
            },
        )
        self.register_tool(
            name="search_content",
            description="Full-text search across all Confluence content.",
            handler=self._search_content,
            permissions_required=["confluence:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "limit": {"type": "integer", "description": "Max results"},
                },
                "required": ["query"],
            },
        )

    async def _search_pages(self, query: str, space: str = "") -> list[dict[str, Any]]:
        q = query.lower()
        results = [
            p for p in MOCK_PAGES
            if q in p["title"].lower() or q in p.get("content", "").lower()
        ]
        if space:
            results = [p for p in results if p["space"].lower() == space.lower()]
        return [
            {k: v for k, v in p.items() if k != "content"}
            for p in results
        ]

    async def _get_page(self, page_id: str) -> dict[str, Any] | None:
        for page in MOCK_PAGES:
            if page["id"].lower() == page_id.lower():
                return page
        return {"error": f"Page {page_id} not found"}

    async def _list_spaces(self) -> list[dict[str, Any]]:
        return MOCK_SPACES

    async def _get_page_children(self, page_id: str) -> list[dict[str, Any]]:
        # Simplified: return pages in same space
        parent = await self._get_page(page_id)
        if "error" in parent:
            return [parent]
        return [
            {k: v for k, v in p.items() if k != "content"}
            for p in MOCK_PAGES if p["space"] == parent["space"] and p["id"] != page_id
        ]

    async def _search_content(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        results = await self._search_pages(query)
        return results[:limit]