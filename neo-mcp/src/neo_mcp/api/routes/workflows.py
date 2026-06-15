"""Workflow execution API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ...orchestrator.demo_workflows import (
    DEMO_WORKFLOWS,
    create_phoenix_workflow,
    get_demo_workflow,
)
from ...orchestrator.workflow import WorkflowDefinition

router = APIRouter(prefix="/api/v1/workflows", tags=["workflows"])


def _get_orchestrator(request: Request):
    """Get the workflow orchestrator from app state."""
    return request.app.state.orchestrator


@router.get("")
async def list_workflows(request: Request) -> dict[str, Any]:
    """List all registered workflows."""
    orchestrator = _get_orchestrator(request)
    workflows = orchestrator.list_workflows()
    return {
        "workflows": [
            {
                "id": w.id,
                "name": w.name,
                "description": w.description,
                "version": w.version,
                "step_count": len(w.steps),
                "tags": w.tags,
            }
            for w in workflows
        ],
        "count": len(workflows),
    }


@router.get("/demo")
async def list_demo_workflows() -> dict[str, Any]:
    """List available demo workflows."""
    return {
        "workflows": [
            {
                "name": name,
                "description": wf.description,
                "step_count": len(wf.steps),
            }
            for name, wf in DEMO_WORKFLOWS.items()
        ],
        "count": len(DEMO_WORKFLOWS),
    }


@router.post("/execute")
async def execute_workflow(
    request: Request,
    workflow_name: str = "phoenix_investigation",
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a registered workflow."""
    orchestrator = _get_orchestrator(request)

    # Get or create the workflow
    workflow = get_demo_workflow(workflow_name)

    # Register and execute
    orchestrator.register_workflow(workflow)
    execution = await orchestrator.execute_workflow(workflow.id, context or {})

    return {
        "execution_id": execution.id,
        "workflow_name": execution.workflow_name,
        "status": execution.status,
        "step_count": len(execution.steps),
        "completed_steps": sum(
            1 for s in execution.steps.values() if hasattr(s, "value") and s.value == "success"
        ),
        "errors": execution.errors,
    }


@router.get("/{execution_id}")
async def get_workflow_status(request: Request, execution_id: str) -> dict[str, Any]:
    """Get the status of a workflow execution."""
    orchestrator = _get_orchestrator(request)
    execution = orchestrator.get_execution(execution_id)
    if not execution:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found")

    return {
        "execution_id": execution.id,
        "workflow_name": execution.workflow_name,
        "status": execution.status,
        "started_at": execution.started_at,
        "completed_at": execution.completed_at,
        "steps": {
            step_id: {
                "status": s.value if hasattr(s, "value") else str(s),
            }
            for step_id, s in execution.steps.items()
        },
        "errors": execution.errors,
    }


@router.get("/executions/list")
async def list_executions(
    request: Request,
    workflow_id: str | None = None,
) -> dict[str, Any]:
    """List all workflow executions."""
    orchestrator = _get_orchestrator(request)
    executions = orchestrator.list_executions(workflow_id)
    return {
        "executions": [
            {
                "id": e.id,
                "workflow_name": e.workflow_name,
                "status": e.status,
                "started_at": e.started_at,
                "completed_at": e.completed_at,
                "step_count": len(e.steps),
            }
            for e in executions
        ],
        "count": len(executions),
    }