"""Jira MCP Server with mock enterprise data and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_PROJECTS = {
    "PHOENIX": {
        "key": "PHOENIX",
        "name": "Project Phoenix",
        "lead": "Alice Chen",
        "status": "in_progress",
        "priority": "critical",
        "description": "Next-generation customer platform migration",
    },
    "NEBULA": {
        "key": "NEBULA",
        "name": "Project Nebula",
        "lead": "Bob Smith",
        "status": "planning",
        "priority": "high",
        "description": "Cloud infrastructure modernization",
    },
    "AURORA": {
        "key": "AURORA",
        "name": "Project Aurora",
        "lead": "Carol Davis",
        "status": "completed",
        "priority": "medium",
        "description": "Data pipeline optimization",
    },
}

MOCK_ISSUES = [
    {
        "id": "PHOENIX-101",
        "project": "PHOENIX",
        "summary": "Migrate authentication service to new platform",
        "status": "in_progress",
        "priority": "critical",
        "assignee": "Alice Chen",
        "reporter": "David Wilson",
        "created": "2025-01-15T08:00:00Z",
        "updated": "2025-03-20T14:30:00Z",
        "labels": ["migration", "security", "phoenix"],
        "description": "Migrate the authentication microservice from legacy to new platform with OAuth 2.1 support.",
        "comments": [
            {"author": "Alice Chen", "date": "2025-03-18", "body": "Auth service migration is 70% complete. Integration tests passing."},
            {"author": "David Wilson", "date": "2025-03-19", "body": "Reviewed the design doc. Looks good, couple of minor comments."},
        ],
    },
    {
        "id": "PHOENIX-102",
        "project": "PHOENIX",
        "summary": "Database schema migration for customer data",
        "status": "in_review",
        "priority": "high",
        "assignee": "Bob Smith",
        "reporter": "Alice Chen",
        "created": "2025-01-20T10:00:00Z",
        "updated": "2025-03-19T16:00:00Z",
        "labels": ["database", "migration", "phoenix"],
        "description": "Design and implement database schema migration strategy for customer data tier.",
        "comments": [
            {"author": "Bob Smith", "date": "2025-03-19", "body": "Schema migration script is ready for review."},
        ],
    },
    {
        "id": "PHOENIX-103",
        "project": "PHOENIX",
        "summary": "API gateway rate limiting configuration",
        "status": "todo",
        "priority": "high",
        "assignee": "Eve Johnson",
        "reporter": "David Wilson",
        "created": "2025-02-01T09:00:00Z",
        "updated": "2025-03-15T11:00:00Z",
        "labels": ["api-gateway", "phoenix"],
        "description": "Configure rate limiting on the new API gateway for the Phoenix platform.",
        "comments": [],
    },
    {
        "id": "PHOENIX-104",
        "project": "PHOENIX",
        "summary": "Load testing for new platform",
        "status": "blocked",
        "priority": "critical",
        "assignee": "Frank Lee",
        "reporter": "Alice Chen",
        "created": "2025-02-10T14:00:00Z",
        "updated": "2025-03-21T09:00:00Z",
        "labels": ["testing", "performance", "phoenix"],
        "description": "Conduct load testing on the new platform to ensure it can handle 50K concurrent users.",
        "comments": [
            {"author": "Frank Lee", "date": "2025-03-21", "body": "Blocked on infrastructure provisioning. Need dev environment to be ready."},
        ],
    },
    {
        "id": "PHOENIX-105",
        "project": "PHOENIX",
        "summary": "Documentation for new API endpoints",
        "status": "todo",
        "priority": "medium",
        "assignee": "Grace Kim",
        "reporter": "Bob Smith",
        "created": "2025-03-01T08:00:00Z",
        "updated": "2025-03-10T10:00:00Z",
        "labels": ["documentation", "phoenix"],
        "description": "Create OpenAPI documentation for all new Phoenix platform endpoints.",
        "comments": [],
    },
    {
        "id": "NEBULA-101",
        "project": "NEBULA",
        "summary": "Cloud provider evaluation",
        "status": "in_progress",
        "priority": "high",
        "assignee": "Bob Smith",
        "reporter": "Carol Davis",
        "created": "2025-03-01T08:00:00Z",
        "updated": "2025-03-20T12:00:00Z",
        "labels": ["cloud", "infrastructure"],
        "description": "Evaluate cloud providers for infrastructure modernization.",
        "comments": [],
    },
]

MOCK_SPRINTS = [
    {"id": 1, "name": "Phoenix Sprint 1", "project": "PHOENIX", "status": "completed", "start_date": "2025-01-01", "end_date": "2025-01-14"},
    {"id": 2, "name": "Phoenix Sprint 2", "project": "PHOENIX", "status": "completed", "start_date": "2025-01-15", "end_date": "2025-01-28"},
    {"id": 3, "name": "Phoenix Sprint 3", "project": "PHOENIX", "status": "active", "start_date": "2025-03-10", "end_date": "2025-03-24"},
]


class JiraServer(EnterpriseMCPServer):
    """Enterprise Jira MCP Server with mock data."""

    def __init__(self, port: int = 8001) -> None:
        super().__init__(
            name="jira",
            version="1.0.0",
            description="Enterprise Jira integration - issue tracking and project management",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    # --- Public API wrappers ---
    async def search_issues(self, project: str = "", status: str = "", assignee: str = "", query: str = "") -> list[dict[str, Any]]:
        return await self._search_issues(project=project, status=status, assignee=assignee, query=query)

    async def get_issue(self, issue_id: str) -> dict[str, Any] | None:
        return await self._get_issue(issue_id=issue_id)

    async def create_issue(self, project: str, summary: str, description: str = "", priority: str = "medium", assignee: str = "") -> dict[str, Any]:
        return await self._create_issue(project=project, summary=summary, description=description, priority=priority, assignee=assignee)

    async def get_project(self, project_key: str) -> dict[str, Any] | None:
        return await self._get_project(project_key=project_key)

    async def list_sprints(self, project: str) -> list[dict[str, Any]]:
        return await self._list_sprints(project=project)

    def _register_tools(self) -> None:
        self.register_tool(
            name="search_issues",
            description="Search for Jira issues by project, status, assignee, or text query. Use this to find issues related to any project or topic.",
            handler=self._search_issues,
            permissions_required=["jira:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "Project key (e.g., PHOENIX)"},
                    "status": {"type": "string", "description": "Filter by status (todo, in_progress, in_review, blocked, completed)"},
                    "assignee": {"type": "string", "description": "Filter by assignee name"},
                    "query": {"type": "string", "description": "Free text search in summary and description"},
                },
            },
        )
        self.register_tool(
            name="get_issue",
            description="Get detailed information about a specific Jira issue by its ID.",
            handler=self._get_issue,
            permissions_required=["jira:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "issue_id": {"type": "string", "description": "Issue ID (e.g., PHOENIX-101)"},
                },
                "required": ["issue_id"],
            },
        )
        self.register_tool(
            name="create_issue",
            description="Create a new Jira issue in a project.",
            handler=self._create_issue,
            permissions_required=["jira:write"],
            input_schema={
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "Project key"},
                    "summary": {"type": "string", "description": "Issue summary/title"},
                    "description": {"type": "string", "description": "Issue description"},
                    "priority": {"type": "string", "description": "Priority level"},
                    "assignee": {"type": "string", "description": "Assignee name"},
                },
                "required": ["project", "summary"],
            },
        )
        self.register_tool(
            name="update_issue",
            description="Update an existing Jira issue's fields.",
            handler=self._update_issue,
            permissions_required=["jira:write"],
            input_schema={
                "type": "object",
                "properties": {
                    "issue_id": {"type": "string", "description": "Issue ID to update"},
                    "status": {"type": "string", "description": "New status"},
                    "assignee": {"type": "string", "description": "New assignee"},
                    "comment": {"type": "string", "description": "Comment to add"},
                },
                "required": ["issue_id"],
            },
        )
        self.register_tool(
            name="get_project",
            description="Get project details by project key.",
            handler=self._get_project,
            permissions_required=["jira:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "project_key": {"type": "string", "description": "Project key (e.g., PHOENIX)"},
                },
                "required": ["project_key"],
            },
        )
        self.register_tool(
            name="list_sprints",
            description="List all sprints for a given project.",
            handler=self._list_sprints,
            permissions_required=["jira:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "Project key"},
                },
                "required": ["project"],
            },
        )

    async def _search_issues(
        self,
        project: str = "",
        status: str = "",
        assignee: str = "",
        query: str = "",
    ) -> list[dict[str, Any]]:
        results = list(MOCK_ISSUES)
        if project:
            results = [i for i in results if i["project"].upper() == project.upper()]
        if status:
            results = [i for i in results if i["status"] == status]
        if assignee:
            results = [i for i in results if assignee.lower() in i.get("assignee", "").lower()]
        if query:
            q = query.lower()
            results = [
                i for i in results
                if q in i["summary"].lower() or q in i.get("description", "").lower()
            ]
        # Return summary view (without full comments for brevity)
        return [
            {k: v for k, v in i.items() if k != "comments"}
            for i in results
        ]

    async def _get_issue(self, issue_id: str) -> dict[str, Any] | None:
        for issue in MOCK_ISSUES:
            if issue["id"].upper() == issue_id.upper():
                return issue
        return {"error": f"Issue {issue_id} not found"}

    async def _create_issue(
        self,
        project: str,
        summary: str,
        description: str = "",
        priority: str = "medium",
        assignee: str = "",
    ) -> dict[str, Any]:
        new_issue = {
            "id": f"{project.upper()}-{len(MOCK_ISSUES) + 100}",
            "project": project.upper(),
            "summary": summary,
            "status": "todo",
            "priority": priority,
            "assignee": assignee,
            "reporter": "system",
            "created": "2025-03-21T12:00:00Z",
            "updated": "2025-03-21T12:00:00Z",
            "labels": [],
            "description": description,
            "comments": [],
        }
        MOCK_ISSUES.append(new_issue)
        return {"status": "created", "issue": new_issue["id"]}

    async def _update_issue(
        self,
        issue_id: str,
        status: str = "",
        assignee: str = "",
        comment: str = "",
    ) -> dict[str, Any]:
        for issue in MOCK_ISSUES:
            if issue["id"].upper() == issue_id.upper():
                if status:
                    issue["status"] = status
                if assignee:
                    issue["assignee"] = assignee
                if comment:
                    issue["comments"].append({
                        "author": "system",
                        "date": "2025-03-21",
                        "body": comment,
                    })
                issue["updated"] = "2025-03-21T12:00:00Z"
                return {"status": "updated", "issue": issue_id}
        return {"error": f"Issue {issue_id} not found"}

    async def _get_project(self, project_key: str) -> dict[str, Any] | None:
        project = MOCK_PROJECTS.get(project_key.upper())
        if project:
            return project
        return {"error": f"Project {project_key} not found"}

    async def _list_sprints(self, project: str) -> list[dict[str, Any]]:
        return [s for s in MOCK_SPRINTS if s["project"].upper() == project.upper()]