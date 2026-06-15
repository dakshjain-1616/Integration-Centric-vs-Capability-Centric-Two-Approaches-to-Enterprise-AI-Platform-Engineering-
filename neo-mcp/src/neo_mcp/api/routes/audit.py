"""Audit log querying API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ...observability.audit import AuditEvent

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


def _get_audit_logger(request: Request):
    """Get the audit logger from app state."""
    return request.app.state.audit_logger


@router.get("")
async def query_audit_logs(
    request: Request,
    event_type: str | None = None,
    user_id: str | None = None,
    tool_name: str | None = None,
    status: str | None = None,
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Query audit logs with filtering."""
    logger = _get_audit_logger(request)
    events = logger.query(
        event_type=event_type,
        user_id=user_id,
        tool_name=tool_name,
        status=status,
        limit=limit + offset,
    )

    # Apply offset
    if offset > 0:
        events = events[offset:]

    return {
        "events": [e.to_dict() for e in events[:limit]],
        "count": min(len(events), limit),
        "total": len(logger._events) if hasattr(logger, "_events") else 0,
    }


@router.get("/{event_id}")
async def get_audit_event(request: Request, event_id: str) -> dict[str, Any]:
    """Get a specific audit event by ID."""
    logger = _get_audit_logger(request)
    events = logger.query(limit=10000)
    for event in events:
        if event.event_id == event_id:
            return {"event": event.to_dict()}
    raise HTTPException(status_code=404, detail=f"Audit event '{event_id}' not found")


@router.get("/types/list")
async def list_event_types(request: Request) -> dict[str, Any]:
    """List all distinct event types in the audit log."""
    logger = _get_audit_logger(request)
    events = logger.query(limit=10000)
    event_types = sorted(set(e.event_type for e in events if e.event_type))
    return {"event_types": event_types, "count": len(event_types)}


@router.get("/stats/summary")
async def audit_summary(request: Request) -> dict[str, Any]:
    """Get a summary of audit log statistics."""
    logger = _get_audit_logger(request)
    events = logger.query(limit=10000)

    total = len(events)
    by_type: dict[str, int] = {}
    by_status: dict[str, int] = {}

    for e in events:
        by_type[e.event_type] = by_type.get(e.event_type, 0) + 1
        by_status[e.status] = by_status.get(e.status, 0) + 1

    return {
        "total_events": total,
        "by_type": by_type,
        "by_status": by_status,
    }


@router.post("/log")
async def log_audit_event(
    request: Request,
    event_type: str,
    user_id: str = "",
    tool_name: str = "",
    server_name: str = "",
    parameters: dict[str, Any] | None = None,
    result_summary: str = "",
    status: str = "success",
) -> dict[str, Any]:
    """Directly log an audit event."""
    logger = _get_audit_logger(request)
    event = AuditEvent(
        event_type=event_type,
        user_id=user_id,
        tool_name=tool_name,
        server_name=server_name,
        parameters=parameters or {},
        result_summary=result_summary,
        status=status,
    )
    logger.log(event)
    return {"event_id": event.event_id, "status": "logged"}