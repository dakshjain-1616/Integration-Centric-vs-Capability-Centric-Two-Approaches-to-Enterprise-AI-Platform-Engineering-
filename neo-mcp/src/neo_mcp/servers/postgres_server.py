"""PostgreSQL MCP Server with mock enterprise database and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_TABLES = [
    {"schema": "public", "name": "customers", "rows": 50000, "columns": 12, "description": "Customer master data"},
    {"schema": "public", "name": "orders", "rows": 250000, "columns": 8, "description": "Customer orders"},
    {"schema": "public", "name": "products", "rows": 5000, "columns": 15, "description": "Product catalog"},
    {"schema": "analytics", "name": "daily_metrics", "rows": 3650, "columns": 20, "description": "Daily business metrics"},
    {"schema": "audit", "name": "audit_log", "rows": 1000000, "columns": 6, "description": "System audit log"},
]

MOCK_QUERY_RESULTS = {
    "select count(*) from customers": [{"count": 50000}],
    "select count(*) from orders": [{"count": 250000}],
    "select * from customers limit 5": [
        {"id": 1, "name": "Acme Corp", "tier": "premium", "status": "active", "created": "2023-01-15"},
        {"id": 2, "name": "GlobalTech", "tier": "enterprise", "status": "active", "created": "2023-03-20"},
        {"id": 3, "name": "DataFlow", "tier": "premium", "status": "active", "created": "2022-11-10"},
        {"id": 4, "name": "CloudNine", "tier": "standard", "status": "active", "created": "2024-01-05"},
        {"id": 5, "name": "StartupXYZ", "tier": "free", "status": "trial", "created": "2024-06-01"},
    ],
    "select * from daily_metrics order by date desc limit 7": [
        {"date": "2025-03-21", "active_users": 45230, "new_signups": 450, "revenue": 125000, "api_calls": 2500000},
        {"date": "2025-03-20", "active_users": 44800, "new_signups": 423, "revenue": 122000, "api_calls": 2450000},
        {"date": "2025-03-19", "active_users": 44100, "new_signups": 398, "revenue": 118000, "api_calls": 2380000},
        {"date": "2025-03-18", "active_users": 43500, "new_signups": 410, "revenue": 120000, "api_calls": 2400000},
        {"date": "2025-03-17", "active_users": 42800, "new_signups": 387, "revenue": 115000, "api_calls": 2350000},
        {"date": "2025-03-16", "active_users": 42000, "new_signups": 365, "revenue": 112000, "api_calls": 2300000},
        {"date": "2025-03-15", "active_users": 41500, "new_signups": 380, "revenue": 114000, "api_calls": 2280000},
    ],
}

# SQL pattern matching for mock queries
MOCK_SQL_PATTERNS = [
    (lambda q: "count" in q.lower() and "customers" in q.lower(), [{"count": 50000}]),
    (lambda q: "count" in q.lower() and "orders" in q.lower(), [{"count": 250000}]),
    (lambda q: "customers" in q.lower() and "limit" in q.lower(), [
        {"id": 1, "name": "Acme Corp", "tier": "premium", "status": "active", "created": "2023-01-15"},
        {"id": 2, "name": "GlobalTech", "tier": "enterprise", "status": "active", "created": "2023-03-20"},
        {"id": 3, "name": "DataFlow", "tier": "premium", "status": "active", "created": "2022-11-10"},
    ]),
    (lambda q: "daily_metrics" in q.lower() and "limit" in q.lower(), MOCK_QUERY_RESULTS["select * from daily_metrics order by date desc limit 7"]),
    (lambda q: "users" in q.lower() and "active" in q.lower(), [{"active_users": 45230}]),
    (lambda q: "revenue" in q.lower() and "today" in q.lower(), [{"revenue_today": 125000}]),
]


class PostgresServer(EnterpriseMCPServer):
    """Enterprise PostgreSQL MCP Server with mock database data."""

    def __init__(self, port: int = 8006) -> None:
        super().__init__(
            name="postgres",
            version="1.0.0",
            description="Enterprise PostgreSQL database integration - query execution and schema exploration",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            name="query_database",
            description="Execute a SQL query against the database and return results. Supports SELECT, COUNT, and LIMIT operations.",
            handler=self._query_database,
            permissions_required=["database:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "SQL query to execute"},
                    "limit": {"type": "integer", "description": "Maximum number of rows to return"},
                },
                "required": ["query"],
            },
        )
        self.register_tool(
            name="list_tables",
            description="List all database tables with schema, row counts, and descriptions.",
            handler=self._list_tables,
            permissions_required=["database:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "schema": {"type": "string", "description": "Filter by schema name"},
                },
            },
        )
        self.register_tool(
            name="get_table_schema",
            description="Get the column definitions for a specific table.",
            handler=self._get_table_schema,
            permissions_required=["database:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "table_name": {"type": "string", "description": "Table name"},
                    "schema": {"type": "string", "description": "Schema name (default: public)"},
                },
                "required": ["table_name"],
            },
        )
        self.register_tool(
            name="get_database_stats",
            description="Get database-wide statistics including total tables, row counts, and size estimates.",
            handler=self._get_database_stats,
            permissions_required=["database:read"],
            input_schema={
                "type": "object",
                "properties": {},
            },
        )
        self.register_tool(
            name="explain_query",
            description="Get an estimated query execution plan for a SQL query without executing it.",
            handler=self._explain_query,
            permissions_required=["database:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "SQL query to explain"},
                },
                "required": ["query"],
            },
        )

    async def _query_database(self, query: str, limit: int = 100) -> list[dict[str, Any]]:
        """Execute a mock SQL query against the database."""
        # Check exact match first
        normalized = query.strip().rstrip(";").strip()
        if normalized in MOCK_QUERY_RESULTS:
            results = MOCK_QUERY_RESULTS[normalized]
        else:
            # Try pattern matching
            matched = False
            results = []
            for matcher, mock_results in MOCK_SQL_PATTERNS:
                if matcher(query):
                    results = mock_results
                    matched = True
                    break

            if not matched:
                # Generate mock response based on query type
                q = query.lower()
                if "select" in q and "from" in q:
                    # Extract table name
                    parts = q.split("from")
                    if len(parts) > 1:
                        table_part = parts[1].strip().split()[0].strip("\"'")
                        results = [{"message": f"Query executed successfully against {table_part}", "rows_affected": 100}]
                    else:
                        results = [{"message": "Query executed successfully"}]
                else:
                    results = [{"message": "Query executed successfully"}]

        # Apply limit
        if limit and len(results) > limit:
            results = results[:limit]

        return results

    async def _list_tables(self, schema: str = "") -> list[dict[str, Any]]:
        if schema:
            return [t for t in MOCK_TABLES if t["schema"].lower() == schema.lower()]
        return MOCK_TABLES

    async def _get_table_schema(self, table_name: str, schema: str = "public") -> dict[str, Any]:
        """Get column definitions for a table."""
        mock_schemas = {
            "customers": [
                {"column": "id", "type": "SERIAL", "nullable": False, "primary_key": True},
                {"column": "name", "type": "VARCHAR(255)", "nullable": False},
                {"column": "email", "type": "VARCHAR(255)", "nullable": False, "unique": True},
                {"column": "tier", "type": "VARCHAR(50)", "nullable": False, "default": "'standard'"},
                {"column": "status", "type": "VARCHAR(50)", "nullable": False},
                {"column": "created_at", "type": "TIMESTAMP", "nullable": False, "default": "NOW()"},
                {"column": "updated_at", "type": "TIMESTAMP", "nullable": True},
            ],
            "orders": [
                {"column": "id", "type": "SERIAL", "nullable": False, "primary_key": True},
                {"column": "customer_id", "type": "INTEGER", "nullable": False, "references": "customers(id)"},
                {"column": "total", "type": "DECIMAL(10,2)", "nullable": False},
                {"column": "status", "type": "VARCHAR(50)", "nullable": False},
                {"column": "created_at", "type": "TIMESTAMP", "nullable": False, "default": "NOW()"},
            ],
            "daily_metrics": [
                {"column": "date", "type": "DATE", "nullable": False, "primary_key": True},
                {"column": "active_users", "type": "INTEGER", "nullable": False},
                {"column": "new_signups", "type": "INTEGER", "nullable": False},
                {"column": "revenue", "type": "DECIMAL(12,2)", "nullable": False},
                {"column": "api_calls", "type": "BIGINT", "nullable": False},
            ],
        }

        t = table_name.lower()
        if t in mock_schemas:
            return {"table": f"{schema}.{table_name}", "columns": mock_schemas[t]}
        return {"error": f"Table '{schema}.{table_name}' not found", "columns": []}

    async def _get_database_stats(self) -> dict[str, Any]:
        """Get database-wide statistics."""
        total_rows = sum(t["rows"] for t in MOCK_TABLES)
        return {
            "total_tables": len(MOCK_TABLES),
            "total_rows": total_rows,
            "total_schemas": len(set(t["schema"] for t in MOCK_TABLES)),
            "size_estimate_mb": round(total_rows * 0.5, 1),
            "active_connections": 12,
            "max_connections": 100,
            "uptime_days": 145,
            "cache_hit_ratio": 0.97,
        }

    async def _explain_query(self, query: str) -> list[dict[str, Any]]:
        """Get a mock query execution plan."""
        q = query.lower()
        plans = []
        if "customers" in q:
            plans.append({"node": "Seq Scan on customers", "cost": "0.00..850.00", "rows": 50000})
        if "orders" in q:
            plans.append({"node": "Seq Scan on orders", "cost": "0.00..4200.00", "rows": 250000})
        if "daily_metrics" in q:
            plans.append({"node": "Index Scan using idx_daily_metrics_date on daily_metrics", "cost": "0.28..180.00", "rows": 3650})
        if "where" in q:
            plans.append({"node": "Filter", "cost": "0.00..5.00", "rows": 10})
        if "limit" in q:
            plans.append({"node": "Limit", "cost": "0.00..0.01", "rows": 5})

        if not plans:
            plans.append({"node": "Unknown query plan", "cost": "N/A", "rows": 0})

        return [
            {"query_plan": {"plan": plans}},
            {"note": "EXPLAIN output is estimated (no actual execution)"},
        ]