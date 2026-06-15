"""Marketplace API routes — publish, discover, version marketplace items."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ...marketplace.models import ApprovalStatus, ItemType, MarketplaceItem

router = APIRouter(prefix="/api/v1/marketplace", tags=["marketplace"])


def _get_marketplace(request: Request):
    """Get the marketplace registry from app state."""
    return request.app.state.marketplace


@router.get("")
async def list_marketplace(
    request: Request,
    query: str | None = None,
    item_type: str | None = None,
    tags: str | None = None,
) -> dict[str, Any]:
    """List marketplace items with optional filtering."""
    registry = _get_marketplace(request)

    it: ItemType | None = None
    if item_type:
        try:
            it = ItemType(item_type)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid item_type '{item_type}'. Must be one of: {[t.value for t in ItemType]}",
            )

    tag_list = tags.split(",") if tags else None
    items = registry.discover(query=query, item_type=it, tags=tag_list)
    return {"items": items, "count": len(items)}


@router.get("/all")
async def list_all_marketplace(
    request: Request,
    include_unapproved: bool = False,
) -> dict[str, Any]:
    """List all marketplace items."""
    registry = _get_marketplace(request)
    items = registry.list_all(include_unapproved=include_unapproved)
    return {"items": items, "count": len(items)}


@router.post("/publish")
async def publish_to_marketplace(
    request: Request,
    name: str,
    item_type: str,
    description: str,
    author: str,
    team: str = "",
    version: str = "1.0.0",
    capabilities: list[str] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Publish a new item to the marketplace."""
    registry = _get_marketplace(request)

    try:
        it = ItemType(item_type)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid item_type '{item_type}'. Must be one of: {[t.value for t in ItemType]}",
        )

    item = MarketplaceItem(
        item_type=it,
        name=name,
        description=description,
        author=author,
        team=team,
        version=version,
        capabilities=capabilities or [],
        tags=tags or [],
        approval_status=ApprovalStatus.APPROVED,
    )
    registry.publish(item)

    if hasattr(request.app.state, "audit_logger") and request.app.state.audit_logger:
        from ...observability.audit import AuditEvent
        request.app.state.audit_logger.log(
            AuditEvent(
                event_type="marketplace.publish",
                result_summary=f"Published {item_type} '{name}' v{version}",
            )
        )

    return {"item": item.to_dict()}


@router.get("/{item_id}")
async def get_marketplace_item(request: Request, item_id: str) -> dict[str, Any]:
    """Get a specific marketplace item by ID."""
    registry = _get_marketplace(request)
    item = registry.get_item(item_id)
    if not item:
        # Try by name
        item = registry.get_item_by_name(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Marketplace item '{item_id}' not found")
    return {"item": item.to_dict()}


@router.post("/{item_id}/versions")
async def create_marketplace_version(
    request: Request,
    item_id: str,
    version: str,
    description: str = "",
) -> dict[str, Any]:
    """Create a new version of a marketplace item."""
    registry = _get_marketplace(request)
    item = registry.get_item(item_id)
    if not item:
        item = registry.get_item_by_name(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Marketplace item '{item_id}' not found")

    new_item = MarketplaceItem(
        item_type=item.item_type,
        name=item.name,
        description=description or item.description,
        version=version,
        author=item.author,
        team=item.team,
        capabilities=item.capabilities,
        tags=item.tags,
        approval_status=ApprovalStatus.DRAFT,
    )
    registry.publish(new_item)
    return {"item": new_item.to_dict()}


@router.put("/{item_id}/status")
async def update_item_status(
    request: Request,
    item_id: str,
    status: str,
) -> dict[str, Any]:
    """Update the approval status of a marketplace item."""
    registry = _get_marketplace(request)
    try:
        new_status = ApprovalStatus(status)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{status}'. Must be one of: {[s.value for s in ApprovalStatus]}",
        )

    success = registry.update_status(item_id, new_status)
    if not success:
        raise HTTPException(status_code=404, detail=f"Marketplace item '{item_id}' not found")
    return {"status": "updated", "item_id": item_id, "approval_status": status}