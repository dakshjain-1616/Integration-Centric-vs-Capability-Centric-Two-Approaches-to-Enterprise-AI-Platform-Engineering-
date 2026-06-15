"""GitHub MCP Server with mock enterprise data and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_REPOS = [
    {"id": 1, "name": "phoenix-platform", "full_name": "acme-corp/phoenix-platform", "description": "Next-gen customer platform", "language": "Python", "stars": 42, "forks": 12, "private": True, "default_branch": "main"},
    {"id": 2, "name": "phoenix-auth-service", "full_name": "acme-corp/phoenix-auth-service", "description": "Authentication microservice for Phoenix", "language": "Go", "stars": 18, "forks": 5, "private": True, "default_branch": "main"},
    {"id": 3, "name": "phoenix-api-gateway", "full_name": "acme-corp/phoenix-api-gateway", "description": "API Gateway for Phoenix platform", "language": "Rust", "stars": 25, "forks": 7, "private": True, "default_branch": "develop"},
    {"id": 4, "name": "docs-portal", "full_name": "acme-corp/docs-portal", "description": "Enterprise documentation portal", "language": "TypeScript", "stars": 10, "forks": 3, "private": False, "default_branch": "main"},
    {"id": 5, "name": "infra-toolkit", "full_name": "acme-corp/infra-toolkit", "description": "Infrastructure automation tools", "language": "HCL", "stars": 30, "forks": 8, "private": True, "default_branch": "main"},
]

MOCK_PRS = [
    {"number": 101, "title": "feat: Add OAuth 2.1 support to auth service", "repo": "phoenix-auth-service", "state": "open", "author": "alice-chen", "created": "2025-03-15", "updated": "2025-03-20", "labels": ["enhancement", "security"], "reviewers": ["david-wilson", "bob-smith"]},
    {"number": 102, "title": "fix: Rate limiter race condition in API gateway", "repo": "phoenix-api-gateway", "state": "open", "author": "eve-johnson", "created": "2025-03-18", "updated": "2025-03-21", "labels": ["bug", "critical"], "reviewers": ["alice-chen"]},
    {"number": 103, "title": "docs: Update API documentation for v2 endpoints", "repo": "docs-portal", "state": "merged", "author": "grace-kim", "created": "2025-03-10", "updated": "2025-03-15", "labels": ["documentation"], "merged_by": "alice-chen"},
    {"number": 104, "title": "feat: Database migration scripts for customer data", "repo": "phoenix-platform", "state": "open", "author": "bob-smith", "created": "2025-03-19", "updated": "2025-03-21", "labels": ["enhancement", "database"], "reviewers": ["alice-chen", "frank-lee"]},
    {"number": 105, "title": "fix: Schema validation error in customer API", "repo": "phoenix-platform", "state": "closed", "author": "frank-lee", "created": "2025-03-14", "updated": "2025-03-16", "labels": ["bug"], "merged_by": "alice-chen"},
]

MOCK_COMMITS = [
    {"sha": "a1b2c3d4", "repo": "phoenix-platform", "message": "feat: Add customer data migration script", "author": "bob-smith", "date": "2025-03-19", "branch": "main"},
    {"sha": "e5f6g7h8", "repo": "phoenix-platform", "message": "fix: Correct schema validation on customer endpoint", "author": "frank-lee", "date": "2025-03-18", "branch": "develop"},
    {"sha": "i9j0k1l2", "repo": "phoenix-auth-service", "message": "feat: Implement OAuth 2.1 authorization code flow", "author": "alice-chen", "date": "2025-03-17", "branch": "main"},
    {"sha": "m3n4o5p6", "repo": "phoenix-api-gateway", "message": "fix: Resolve race condition in rate limiter", "author": "eve-johnson", "date": "2025-03-20", "branch": "feature/rate-limiter-fix"},
    {"sha": "q7r8s9t0", "repo": "phoenix-platform", "message": "chore: Update dependencies for security patches", "author": "david-wilson", "date": "2025-03-16", "branch": "main"},
    {"sha": "u1v2w3x4", "repo": "docs-portal", "message": "docs: Add v2 API endpoint documentation", "author": "grace-kim", "date": "2025-03-10", "branch": "main"},
]

MOCK_GH_ISSUES = [
    {"number": 201, "repo": "phoenix-platform", "title": "Investigate memory leak in customer service", "state": "open", "author": "frank-lee", "created": "2025-03-20", "labels": ["bug", "performance"], "comments": 3},
    {"number": 202, "repo": "phoenix-platform", "title": "Add unit tests for data migration module", "state": "open", "author": "bob-smith", "created": "2025-03-18", "labels": ["enhancement", "testing"], "comments": 1},
    {"number": 203, "repo": "phoenix-auth-service", "title": "Token refresh endpoint returns 401", "state": "open", "author": "david-wilson", "created": "2025-03-19", "labels": ["bug", "critical"], "comments": 5},
]


class GitHubServer(EnterpriseMCPServer):
    """Enterprise GitHub MCP Server with mock data."""

    def __init__(self, port: int = 8002) -> None:
        super().__init__(
            name="github",
            version="1.0.0",
            description="Enterprise GitHub integration - code repositories, pull requests, and commits",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    # --- Public API wrappers ---
    async def search_repos(self, query: str = "", language: str = "") -> list[dict[str, Any]]:
        return await self._search_repos(query=query, language=language)

    async def get_repo(self, name: str) -> dict[str, Any] | None:
        return await self._get_repo(name=name)

    async def list_pull_requests(self, repo: str, state: str = "") -> list[dict[str, Any]]:
        return await self._list_pull_requests(repo=repo, state=state)

    async def list_issues(self, repo: str, state: str = "") -> list[dict[str, Any]]:
        return await self._list_gh_issues(repo=repo, state=state)

    async def list_commits(self, repo: str, branch: str = "") -> list[dict[str, Any]]:
        return await self._list_commits(repo=repo, branch=branch)

    def _register_tools(self) -> None:
        self.register_tool(
            name="search_repos",
            description="Search for repositories by name, description, or language.",
            handler=self._search_repos,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "language": {"type": "string", "description": "Filter by language"},
                },
            },
        )
        self.register_tool(
            name="get_repo",
            description="Get detailed information about a specific repository.",
            handler=self._get_repo,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Repository name"},
                },
                "required": ["name"],
            },
        )
        self.register_tool(
            name="list_pull_requests",
            description="List pull requests for a repository, optionally filtered by state.",
            handler=self._list_pull_requests,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "description": "Filter by state (open, closed, merged)"},
                },
                "required": ["repo"],
            },
        )
        self.register_tool(
            name="get_pull_request",
            description="Get detailed information about a specific pull request.",
            handler=self._get_pull_request,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "Repository name"},
                    "pr_number": {"type": "integer", "description": "Pull request number"},
                },
                "required": ["repo", "pr_number"],
            },
        )
        self.register_tool(
            name="list_commits",
            description="List commits for a repository, optionally filtered by branch.",
            handler=self._list_commits,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "Repository name"},
                    "branch": {"type": "string", "description": "Filter by branch"},
                },
                "required": ["repo"],
            },
        )
        self.register_tool(
            name="list_issues",
            description="List GitHub issues for a repository.",
            handler=self._list_gh_issues,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "description": "Filter by state (open, closed)"},
                },
                "required": ["repo"],
            },
        )
        self.register_tool(
            name="search_code",
            description="Search for code across repositories.",
            handler=self._search_code,
            permissions_required=["github:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "repo": {"type": "string", "description": "Limit to specific repository"},
                },
                "required": ["query"],
            },
        )

    async def _search_repos(self, query: str = "", language: str = "") -> list[dict[str, Any]]:
        results = list(MOCK_REPOS)
        if query:
            q = query.lower()
            results = [r for r in results if q in r["name"].lower() or q in r.get("description", "").lower()]
        if language:
            results = [r for r in results if r["language"].lower() == language.lower()]
        return results

    async def _get_repo(self, name: str) -> dict[str, Any] | None:
        for repo in MOCK_REPOS:
            if repo["name"].lower() == name.lower() or repo["full_name"].lower() == name.lower():
                return repo
        return {"error": f"Repository '{name}' not found"}

    async def _list_pull_requests(self, repo: str, state: str = "") -> list[dict[str, Any]]:
        results = [pr for pr in MOCK_PRS if pr["repo"].lower() == repo.lower()]
        if state:
            results = [pr for pr in results if pr["state"].lower() == state.lower()]
        return results

    async def _get_pull_request(self, repo: str, pr_number: int) -> dict[str, Any] | None:
        for pr in MOCK_PRS:
            if pr["repo"].lower() == repo.lower() and pr["number"] == pr_number:
                return pr
        return {"error": f"PR #{pr_number} not found in {repo}"}

    async def _list_commits(self, repo: str, branch: str = "") -> list[dict[str, Any]]:
        results = [c for c in MOCK_COMMITS if c["repo"].lower() == repo.lower()]
        if branch:
            results = [c for c in results if c["branch"].lower() == branch.lower()]
        return results

    async def _list_gh_issues(self, repo: str, state: str = "") -> list[dict[str, Any]]:
        results = [i for i in MOCK_GH_ISSUES if i["repo"].lower() == repo.lower()]
        if state:
            results = [i for i in results if i["state"].lower() == state.lower()]
        return results

    async def _search_code(self, query: str, repo: str = "") -> list[dict[str, Any]]:
        results = []
        if repo:
            results = [
                {"repo": repo, "file": f"src/{query}_handler.py", "match": f"def {query}_handler", "url": f"https://github.com/acme-corp/{repo}/blob/main/src/{query}_handler.py"},
                {"repo": repo, "file": f"tests/test_{query}.py", "match": f"class Test{query.title()}", "url": f"https://github.com/acme-corp/{repo}/blob/main/tests/test_{query}.py"},
            ]
        else:
            for r in ["phoenix-platform", "phoenix-auth-service", "phoenix-api-gateway"]:
                results.append({
                    "repo": r,
                    "file": f"src/{query}_handler.py",
                    "match": f"def {query}_handler",
                    "url": f"https://github.com/acme-corp/{r}/blob/main/src/{query}_handler.py",
                })
        return results