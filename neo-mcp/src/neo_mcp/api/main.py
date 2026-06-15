"""Main FastAPI Platform API application."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..gateway.auth import AuthProvider
from ..gateway.registry import ServerRegistry
from ..gateway.router import GatewayRouter
from ..governance.policy_engine import PolicyEngine
from ..governance.policies import get_default_policies
from ..governance.approval_workflow import ApprovalWorkflow
from ..permissions.manager import PermissionManager, create_default_roles
from ..permissions.model import User, Role, TemporaryGrant, ResourceType, Action
from ..marketplace.registry import MarketplaceRegistry
from ..marketplace.models import MarketplaceItem, ApprovalStatus, ItemType
from ..marketplace.publishing import PublishingWorkflow
from ..multiagent.coordinator import MultiAgentCoordinator
from ..orchestrator.engine import WorkflowOrchestrator
from ..orchestrator.workflow import WorkflowDefinition
from ..observability.audit import AuditLogger, AuditEvent
from ..observability.metrics import MetricsCollector
from ..observability.cost_tracker import CostTracker
from ..observability.tracer import Tracer
from ..observability.dashboards import DashboardRenderer
from ..reliability.health import HealthChecker
from .routes import (
    servers_router,
    policies_router,
    marketplace_router,
    workflows_router,
    audit_router,
)

import logging
logger = logging.getLogger("neo_mcp.api")


def create_platform_api(
    server_registry: ServerRegistry | None = None,
    auth_provider: AuthProvider | None = None,
    policy_engine: PolicyEngine | None = None,
    approval_workflow: ApprovalWorkflow | None = None,
    permission_manager: PermissionManager | None = None,
    marketplace_registry: MarketplaceRegistry | None = None,
    coordinator: MultiAgentCoordinator | None = None,
    orchestrator: WorkflowOrchestrator | None = None,
    audit_logger: AuditLogger | None = None,
    metrics_collector: MetricsCollector | None = None,
    cost_tracker: CostTracker | None = None,
    tracer: Tracer | None = None,
) -> FastAPI:
    app = FastAPI(
        title="Neo MCP Platform API",
        description="Enterprise MCP-Powered AI Platform Management API",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API route modules
    app.include_router(servers_router)
    app.include_router(policies_router)
    app.include_router(marketplace_router)
    app.include_router(workflows_router)
    app.include_router(audit_router)

    # Store references on app.state
    app.state.registry = server_registry or ServerRegistry()
    app.state.auth = auth_provider or AuthProvider()
    app.state.policy_engine = policy_engine or PolicyEngine()
    app.state.approval_workflow = approval_workflow or ApprovalWorkflow()
    app.state.permission_manager = permission_manager or PermissionManager()
    app.state.marketplace = marketplace_registry or MarketplaceRegistry()
    app.state.coordinator = coordinator or MultiAgentCoordinator()
    app.state.orchestrator = orchestrator or WorkflowOrchestrator("")
    app.state.audit_logger = audit_logger or AuditLogger()
    app.state.metrics = metrics_collector or MetricsCollector()
    app.state.cost_tracker = cost_tracker or CostTracker()
    app.state.tracer = tracer or Tracer()
    
    # Add default policies
    for policy in get_default_policies():
        app.state.policy_engine.add_policy(policy)

    @app.get("/health")
    async def health():
        return {"status": "ok", "service": "neo-mcp-platform-api"}

    # Server management endpoints
    @app.get("/api/v1/servers")
    async def list_servers():
        return {"servers": app.state.registry.list_servers()}

    @app.post("/api/v1/servers")
    async def register_server(name: str, url: str, description: str = ""):
        server = app.state.registry.add_server(name, url, description)
        if metrics_collector:
            metrics_collector.increment("server_registrations")
        return {"server": server}

    # Tool endpoints
    @app.get("/api/v1/tools")
    async def list_tools():
        return {"tools": app.state.registry.list_all_tools()}

    # Policy endpoints
    @app.get("/api/v1/policies")
    async def list_policies():
        return {"policies": app.state.policy_engine.list_policies()}

    # Approval endpoints
    @app.get("/api/v1/approvals/pending")
    async def list_pending_approvals():
        return {"approvals": [r.__dict__ for r in app.state.approval_workflow.list_pending()]}

    @app.post("/api/v1/approvals/{approval_id}/approve")
    async def approve_request(approval_id: str, approved_by: str = "admin"):
        success = app.state.approval_workflow.approve(approval_id, approved_by)
        return {"success": success}

    # User management
    @app.get("/api/v1/users")
    async def list_users():
        return {"users": list(app.state.permission_manager._users.values())}

    # Marketplace endpoints
    @app.get("/api/v1/marketplace")
    async def list_marketplace(query: str | None = None, item_type: str | None = None):
        it = ItemType(item_type) if item_type else None
        items = app.state.marketplace.discover(query, it)
        return {"items": items}

    @app.post("/api/v1/marketplace/publish")
    async def publish_to_marketplace(
        name: str, item_type: str, description: str, author: str, team: str = "", version: str = "1.0.0"
    ):
        item = MarketplaceItem(
            item_type=ItemType(item_type),
            name=name,
            description=description,
            author=author,
            team=team,
            version=version,
            approval_status=ApprovalStatus.APPROVED,
        )
        app.state.marketplace.publish(item)
        return {"item": item.to_dict()}

    # Audit endpoints
    @app.get("/api/v1/audit")
    async def query_audit(event_type: str | None = None, user_id: str | None = None, limit: int = 100):
        events = app.state.audit_logger.query(event_type=event_type, user_id=user_id, limit=limit)
        return {"events": [e.to_dict() for e in events]}

    # Metrics endpoints
    @app.get("/api/v1/metrics")
    async def get_metrics():
        snapshot = app.state.metrics.snapshot()
        return {
            "counters": dict(snapshot.counters),
            "gauges": dict(snapshot.gauges),
        }

    # Cost tracking
    @app.get("/api/v1/costs")
    async def get_costs():
        return app.state.cost_tracker.summary()

    # Dashboard
    @app.get("/api/v1/dashboards/engineering")
    async def engineering_dashboard():
        snapshot = app.state.metrics.snapshot()
        cost_summary = app.state.cost_tracker.summary()
        trace_summary = app.state.tracer.summary()
        return {
            "dashboard": DashboardRenderer.render_engineering_dashboard(
                {"counters": dict(snapshot.counters), "gauges": dict(snapshot.gauges), "histograms": dict(snapshot.histograms)},
                cost_summary,
                trace_summary,
            )
        }

    # Workflow execution
    @app.post("/api/v1/workflows/execute")
    async def execute_workflow(workflow_name: str):
        # Use demo workflow
        from ..orchestrator.demo_workflows import create_phoenix_workflow
        workflow = create_phoenix_workflow()
        result = await app.state.orchestrator.execute_workflow(workflow, {})
        return {"result": result}

    return app