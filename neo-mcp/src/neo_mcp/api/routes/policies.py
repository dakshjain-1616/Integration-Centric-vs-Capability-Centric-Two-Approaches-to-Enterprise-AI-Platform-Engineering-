"""Policy management API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ...governance.policies import get_default_policies
from ...governance.policy_engine import Policy, PolicyCondition, PolicyEffect

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])


def _get_policy_engine(request: Request):
    """Get the policy engine from app state."""
    return request.app.state.policy_engine


def _get_approval_workflow(request: Request):
    """Get the approval workflow from app state."""
    return request.app.state.approval_workflow


@router.get("")
async def list_policies(request: Request) -> dict[str, list[dict[str, Any]]]:
    """List all policies."""
    engine = _get_policy_engine(request)
    policies = engine.list_policies()
    return {"policies": policies}


@router.post("")
async def create_policy(
    request: Request,
    name: str,
    description: str,
    effect: str,
    conditions: dict[str, str] | None = None,
    priority: int = 0,
) -> dict[str, Any]:
    """Create a new policy."""
    engine = _get_policy_engine(request)

    try:
        effect_enum = PolicyEffect(effect)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid effect '{effect}'. Must be one of: {[e.value for e in PolicyEffect]}",
        )

    parsed_conditions: dict[PolicyCondition, str] = {}
    if conditions:
        for key, value in conditions.items():
            try:
                condition_enum = PolicyCondition(key)
                parsed_conditions[condition_enum] = value
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid condition '{key}'. Must be one of: {[c.value for c in PolicyCondition]}",
                )

    policy = Policy(
        name=name,
        description=description,
        effect=effect_enum,
        conditions=parsed_conditions,
        priority=priority,
    )
    engine.add_policy(policy)

    if hasattr(request.app.state, "audit_logger") and request.app.state.audit_logger:
        from ...observability.audit import AuditEvent
        request.app.state.audit_logger.log(
            AuditEvent(
                event_type="policy.created",
                result_summary=f"Created policy '{name}' with effect '{effect}'",
            )
        )

    return {"policy": {"id": policy.id, "name": policy.name, "effect": policy.effect.value}}


@router.get("/{policy_id}")
async def get_policy(request: Request, policy_id: str) -> dict[str, Any]:
    """Get a specific policy by ID."""
    engine = _get_policy_engine(request)
    policy = engine.get_policy(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")
    return {"policy": policy}


@router.post("/evaluate")
async def evaluate_policy(
    request: Request,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate a request context against all policies."""
    engine = _get_policy_engine(request)
    evaluation = engine.evaluate(context)
    return {
        "allowed": evaluation.allowed,
        "effect": evaluation.effect.value if hasattr(evaluation.effect, "value") else str(evaluation.effect),
        "matched_policy": evaluation.matched_policy,
        "requires_approval": evaluation.requires_approval,
    }


@router.delete("/{policy_id}")
async def delete_policy(request: Request, policy_id: str) -> dict[str, Any]:
    """Delete a policy."""
    engine = _get_policy_engine(request)
    removed = engine.remove_policy(policy_id)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")
    return {"status": "removed", "policy_id": policy_id}


@router.post("/defaults")
async def load_default_policies(request: Request) -> dict[str, Any]:
    """Load default policies into the policy engine."""
    engine = _get_policy_engine(request)
    count = 0
    for policy in get_default_policies():
        engine.add_policy(policy)
        count += 1
    return {"status": "loaded", "count": count}