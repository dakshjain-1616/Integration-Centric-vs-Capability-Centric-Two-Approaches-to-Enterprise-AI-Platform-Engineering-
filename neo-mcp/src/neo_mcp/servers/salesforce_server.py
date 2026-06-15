"""Salesforce MCP Server with mock enterprise CRM data and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_ACCOUNTS = [
    {"id": "ACC-001", "name": "Acme Corporation", "industry": "Technology", "type": "Customer", "rating": "Hot", "phone": "+1-555-0100", "website": "acme.com", "annual_revenue": 50000000, "employees": 1200, "owner": "sarah.johnson", "created": "2023-01-15"},
    {"id": "ACC-002", "name": "GlobalTech Industries", "industry": "Manufacturing", "type": "Customer", "rating": "Warm", "phone": "+1-555-0200", "website": "globaltech.com", "annual_revenue": 200000000, "employees": 5000, "owner": "mike.peters", "created": "2023-03-20"},
    {"id": "ACC-003", "name": "StartupXYZ", "industry": "Technology", "type": "Prospect", "rating": "Cold", "phone": "+1-555-0300", "website": "startupxyz.io", "annual_revenue": 2000000, "employees": 50, "owner": "sarah.johnson", "created": "2024-06-01"},
    {"id": "ACC-004", "name": "DataFlow Solutions", "industry": "Finance", "type": "Customer", "rating": "Hot", "phone": "+1-555-0400", "website": "dataflow.com", "annual_revenue": 150000000, "employees": 3000, "owner": "james.wilson", "created": "2022-11-10"},
    {"id": "ACC-005", "name": "CloudNine Services", "industry": "Technology", "type": "Partner", "rating": "Warm", "phone": "+1-555-0500", "website": "cloudnine.io", "annual_revenue": 75000000, "employees": 800, "owner": "lisa.chen", "created": "2024-01-05"},
]

MOCK_OPPORTUNITIES = [
    {"id": "OPP-001", "name": "Acme - Platform Migration", "account": "ACC-001", "amount": 1500000, "stage": "Negotiation", "probability": 70, "close_date": "2025-04-30", "owner": "sarah.johnson", "type": "New Business", "description": "Enterprise platform migration deal with Acme"},
    {"id": "OPP-002", "name": "GlobalTech - AI Integration", "account": "ACC-002", "amount": 3000000, "stage": "Proposal", "probability": 40, "close_date": "2025-06-15", "owner": "mike.peters", "type": "New Business", "description": "AI-powered automation suite for GlobalTech"},
    {"id": "OPP-003", "name": "DataFlow - Compliance Suite", "account": "ACC-004", "amount": 800000, "stage": "Closed Won", "probability": 100, "close_date": "2025-02-28", "owner": "james.wilson", "type": "Renewal", "description": "Regulatory compliance software renewal"},
    {"id": "OPP-004", "name": "CloudNine - Partnership Program", "account": "ACC-005", "amount": 250000, "stage": "Discovery", "probability": 20, "close_date": "2025-08-01", "owner": "lisa.chen", "type": "Partner", "description": "Strategic partnership and co-selling agreement"},
    {"id": "OPP-005", "name": "Acme - Support Renewal", "account": "ACC-001", "amount": 450000, "stage": "Closed Won", "probability": 100, "close_date": "2025-01-15", "owner": "sarah.johnson", "type": "Renewal", "description": "Annual support and maintenance renewal"},
]

MOCK_CONTACTS = [
    {"id": "CON-001", "first_name": "John", "last_name": "Smith", "email": "john.smith@acme.com", "phone": "+1-555-0101", "account": "ACC-001", "title": "CTO", "role": "Decision Maker"},
    {"id": "CON-002", "first_name": "Emily", "last_name": "Davis", "email": "emily.davis@acme.com", "phone": "+1-555-0102", "account": "ACC-001", "title": "VP Engineering", "role": "Technical Evaluator"},
    {"id": "CON-003", "first_name": "Robert", "last_name": "Brown", "email": "robert.brown@globaltech.com", "phone": "+1-555-0201", "account": "ACC-002", "title": "CIO", "role": "Decision Maker"},
    {"id": "CON-004", "first_name": "Maria", "last_name": "Garcia", "email": "maria.garcia@dataflow.com", "phone": "+1-555-0401", "account": "ACC-004", "title": "Head of Compliance", "role": "Champion"},
    {"id": "CON-005", "first_name": "Alex", "last_name": "Kim", "email": "alex.kim@cloudnine.io", "phone": "+1-555-0501", "account": "ACC-005", "title": "VP Partnerships", "role": "Champion"},
]


class SalesforceServer(EnterpriseMCPServer):
    """Enterprise Salesforce MCP Server with mock CRM data."""

    def __init__(self, port: int = 8005) -> None:
        super().__init__(
            name="salesforce",
            version="1.0.0",
            description="Enterprise Salesforce integration - CRM, accounts, opportunities and contacts",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    # --- Public API wrappers ---
    async def search_accounts(self, query: str = "", industry: str = "", owner: str = "") -> list[dict[str, Any]]:
        return await self._search_accounts(query=query, industry=industry, owner=owner)

    async def search_opportunities(self, account: str = "", stage: str = "", owner: str = "", min_amount: float = 0) -> list[dict[str, Any]]:
        return await self._search_opportunities(account=account, stage=stage, owner=owner, min_amount=min_amount)

    async def search_contacts(self, query: str = "", account: str = "") -> list[dict[str, Any]]:
        return await self._search_contacts(query=query, account=account)

    def _register_tools(self) -> None:
        self.register_tool(
            name="search_accounts",
            description="Search Salesforce accounts by name, industry, or owner.",
            handler=self._search_accounts,
            permissions_required=["salesforce:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "industry": {"type": "string", "description": "Filter by industry"},
                    "owner": {"type": "string", "description": "Filter by account owner"},
                },
            },
        )
        self.register_tool(
            name="get_account",
            description="Get detailed information about a specific account.",
            handler=self._get_account,
            permissions_required=["salesforce:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "account_id": {"type": "string", "description": "Account ID"},
                },
                "required": ["account_id"],
            },
        )
        self.register_tool(
            name="search_opportunities",
            description="Search sales opportunities by account, stage, owner, or amount range.",
            handler=self._search_opportunities,
            permissions_required=["salesforce:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "account": {"type": "string", "description": "Filter by account ID"},
                    "stage": {"type": "string", "description": "Filter by stage (Discovery, Proposal, Negotiation, Closed Won, Closed Lost)"},
                    "owner": {"type": "string", "description": "Filter by opportunity owner"},
                    "min_amount": {"type": "number", "description": "Minimum deal amount"},
                },
            },
        )
        self.register_tool(
            name="get_opportunity",
            description="Get detailed information about a specific opportunity.",
            handler=self._get_opportunity,
            permissions_required=["salesforce:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "opportunity_id": {"type": "string", "description": "Opportunity ID"},
                },
                "required": ["opportunity_id"],
            },
        )
        self.register_tool(
            name="search_contacts",
            description="Search contacts by name, account, or title.",
            handler=self._search_contacts,
            permissions_required=["salesforce:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "account": {"type": "string", "description": "Filter by account ID"},
                },
            },
        )

    async def _search_accounts(self, query: str = "", industry: str = "", owner: str = "") -> list[dict[str, Any]]:
        results = list(MOCK_ACCOUNTS)
        if query:
            q = query.lower()
            results = [a for a in results if q in a["name"].lower() or q in a.get("description", "").lower()]
        if industry:
            results = [a for a in results if a["industry"].lower() == industry.lower()]
        if owner:
            results = [a for a in results if owner.lower() in a["owner"].lower()]
        return results

    async def _get_account(self, account_id: str) -> dict[str, Any] | None:
        for acc in MOCK_ACCOUNTS:
            if acc["id"].lower() == account_id.lower():
                return acc
        return {"error": f"Account {account_id} not found"}

    async def _search_opportunities(self, account: str = "", stage: str = "", owner: str = "", min_amount: float = 0) -> list[dict[str, Any]]:
        results = list(MOCK_OPPORTUNITIES)
        if account:
            results = [o for o in results if o["account"].lower() == account.lower()]
        if stage:
            results = [o for o in results if o["stage"].lower() == stage.lower()]
        if owner:
            results = [o for o in results if owner.lower() in o["owner"].lower()]
        if min_amount > 0:
            results = [o for o in results if o["amount"] >= min_amount]
        return results

    async def _get_opportunity(self, opportunity_id: str) -> dict[str, Any] | None:
        for opp in MOCK_OPPORTUNITIES:
            if opp["id"].lower() == opportunity_id.lower():
                return opp
        return {"error": f"Opportunity {opportunity_id} not found"}

    async def _search_contacts(self, query: str = "", account: str = "") -> list[dict[str, Any]]:
        results = list(MOCK_CONTACTS)
        if query:
            q = query.lower()
            results = [c for c in results if q in c["first_name"].lower() or q in c["last_name"].lower() or q in c.get("email", "").lower()]
        if account:
            results = [c for c in results if c["account"].lower() == account.lower()]
        return results