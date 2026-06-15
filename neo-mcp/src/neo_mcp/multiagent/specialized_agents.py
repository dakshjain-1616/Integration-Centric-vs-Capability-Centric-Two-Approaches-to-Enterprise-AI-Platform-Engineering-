"""Specialized agents with tailored capabilities and server access."""

from __future__ import annotations

import logging
from typing import Any

from ..agent.runtime import AgentRuntime

logger = logging.getLogger("neo_mcp.multiagent.specialized_agents")


class AgentCapability:
    """Represents a capability an agent can perform."""

    def __init__(
        self,
        name: str,
        description: str,
        required_servers: list[str],
        required_permissions: list[str],
    ) -> None:
        self.name = name
        self.description = description
        self.required_servers = required_servers
        self.required_permissions = required_permissions


class BaseSpecializedAgent:
    """Base class for specialized agents with capability registration."""

    def __init__(
        self,
        name: str,
        description: str,
        runtime: AgentRuntime,
        capabilities: list[AgentCapability] | None = None,
    ) -> None:
        self.name = name
        self.description = description
        self.runtime = runtime
        self.capabilities = capabilities or []
        self._metadata: dict[str, Any] = {}

    def get_capability_summary(self) -> str:
        """Return a human-readable summary of this agent's capabilities."""
        parts = [f"Agent: {self.name}", f"Description: {self.description}"]
        if self.capabilities:
            parts.append("Capabilities:")
            for cap in self.capabilities:
                parts.append(f"  - {cap.name}: {cap.description}")
                parts.append(f"    Servers: {', '.join(cap.required_servers)}")
        return "\n".join(parts)

    async def execute(self, task_description: str, context: dict[str, Any] | None = None) -> Any:
        """Execute a task using the agent runtime."""
        logger.info(f"{self.name} executing task: {task_description[:60]}")
        return await self.runtime.run(task_description, context=context)


class EngineeringAgent(BaseSpecializedAgent):
    """Engineering-focused agent with access to dev tooling."""

    def __init__(self, runtime: AgentRuntime) -> None:
        capabilities = [
            AgentCapability(
                name="code_review",
                description="Analyze pull requests and code changes",
                required_servers=["github"],
                required_permissions=["github:read"],
            ),
            AgentCapability(
                name="issue_tracking",
                description="Search and manage Jira issues and sprints",
                required_servers=["jira"],
                required_permissions=["jira:read", "jira:write"],
            ),
            AgentCapability(
                name="documentation",
                description="Access and search technical documentation",
                required_servers=["confluence"],
                required_permissions=["confluence:read"],
            ),
            AgentCapability(
                name="database_queries",
                description="Execute database queries and examine schema",
                required_servers=["postgres"],
                required_permissions=["postgres:read"],
            ),
            AgentCapability(
                name="incident_analysis",
                description="Analyze production incidents and metrics",
                required_servers=["postgres", "jira", "slack"],
                required_permissions=["postgres:read", "jira:read", "slack:read"],
            ),
        ]
        super().__init__(
            name="EngineeringAgent",
            description="Handles engineering tasks: code review, issue tracking, documentation, database queries, incident analysis",
            runtime=runtime,
            capabilities=capabilities,
        )
        self._metadata["team"] = "engineering"
        self._metadata["domain"] = "software_development"


class SalesAgent(BaseSpecializedAgent):
    """Sales-focused agent with access to CRM and communication tools."""

    def __init__(self, runtime: AgentRuntime) -> None:
        capabilities = [
            AgentCapability(
                name="account_research",
                description="Search and analyze customer accounts",
                required_servers=["salesforce"],
                required_permissions=["salesforce:read"],
            ),
            AgentCapability(
                name="opportunity_analysis",
                description="Track and analyze sales opportunities",
                required_servers=["salesforce"],
                required_permissions=["salesforce:read"],
            ),
            AgentCapability(
                name="customer_communication",
                description="Search and analyze customer communications",
                required_servers=["slack"],
                required_permissions=["slack:read"],
            ),
            AgentCapability(
                name="competitive_intel",
                description="Gather competitive intelligence from documentation",
                required_servers=["confluence"],
                required_permissions=["confluence:read"],
            ),
        ]
        super().__init__(
            name="SalesAgent",
            description="Handles sales tasks: account research, opportunity tracking, customer communication, competitive intelligence",
            runtime=runtime,
            capabilities=capabilities,
        )
        self._metadata["team"] = "sales"
        self._metadata["domain"] = "business_development"


class OperationsAgent(BaseSpecializedAgent):
    """Operations-focused agent with access to monitoring and infrastructure tools."""

    def __init__(self, runtime: AgentRuntime) -> None:
        capabilities = [
            AgentCapability(
                name="infrastructure_monitoring",
                description="Query database metrics and system health",
                required_servers=["postgres"],
                required_permissions=["postgres:read"],
            ),
            AgentCapability(
                name="incident_response",
                description="Track incidents and response activities",
                required_servers=["jira", "slack"],
                required_permissions=["jira:read", "slack:read"],
            ),
            AgentCapability(
                name="change_management",
                description="Review change requests and deployment history",
                required_servers=["github", "confluence"],
                required_permissions=["github:read", "confluence:read"],
            ),
            AgentCapability(
                name="runbook_execution",
                description="Access and execute operational runbooks",
                required_servers=["confluence"],
                required_permissions=["confluence:read"],
            ),
        ]
        super().__init__(
            name="OperationsAgent",
            description="Handles operations tasks: infrastructure monitoring, incident response, change management, runbook execution",
            runtime=runtime,
            capabilities=capabilities,
        )
        self._metadata["team"] = "operations"
        self._metadata["domain"] = "infrastructure"