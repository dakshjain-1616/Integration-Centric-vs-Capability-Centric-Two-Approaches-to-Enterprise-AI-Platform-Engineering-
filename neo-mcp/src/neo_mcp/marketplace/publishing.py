"""Publishing workflow for marketplace items (draft → review → approved → published)."""

from __future__ import annotations

import logging
from typing import Any

from .models import MarketplaceItem, ApprovalStatus, ItemType
from .registry import MarketplaceRegistry

logger = logging.getLogger("neo_mcp.marketplace.publishing")


class PublishingWorkflow:
    """Manages the publishing lifecycle for marketplace items."""

    def __init__(self, registry: MarketplaceRegistry) -> None:
        self._registry = registry
        self._reviews: dict[str, list[dict[str, Any]]] = {}

    def submit_for_review(self, item: MarketplaceItem) -> MarketplaceItem:
        """Submit a draft item for review."""
        item.approval_status = ApprovalStatus.PENDING_REVIEW
        self._registry.publish(item)
        logger.info(f"Item '{item.name}' submitted for review")
        return item

    def review_item(self, item_id: str, approved: bool, reviewer: str, notes: str = "") -> bool:
        """Review and approve/reject a marketplace item."""
        item = self._registry.get_item(item_id)
        if not item:
            return False

        if approved:
            item.approval_status = ApprovalStatus.APPROVED
            logger.info(f"Item '{item.name}' approved by {reviewer}")
        else:
            item.approval_status = ApprovalStatus.REJECTED
            logger.info(f"Item '{item.name}' rejected by {reviewer}: {notes}")

        review_entry = {
            "reviewer": reviewer,
            "approved": approved,
            "notes": notes,
        }
        self._reviews.setdefault(item_id, []).append(review_entry)
        return True

    def get_review_history(self, item_id: str) -> list[dict[str, Any]]:
        return self._reviews.get(item_id, [])

    def create_draft(
        self,
        item_type: ItemType,
        name: str,
        description: str,
        author: str,
        team: str = "",
        capabilities: list[str] | None = None,
    ) -> MarketplaceItem:
        """Create a new draft marketplace item."""
        item = MarketplaceItem(
            item_type=item_type,
            name=name,
            description=description,
            author=author,
            team=team,
            capabilities=capabilities or [],
            approval_status=ApprovalStatus.DRAFT,
        )
        logger.info(f"Draft created: {item_type.value} '{name}' by {author}")
        return item