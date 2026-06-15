"""Marketplace registry — catalog of published agents, tools, workflows with discovery."""

from __future__ import annotations

import logging
from typing import Any

from .models import MarketplaceItem, ApprovalStatus, ItemType

logger = logging.getLogger("neo_mcp.marketplace.registry")


class MarketplaceRegistry:
    """Central registry for marketplace items with discovery and versioning."""

    def __init__(self) -> None:
        self._items: dict[str, MarketplaceItem] = {}
        self._versions: dict[str, list[MarketplaceItem]] = {}  # name -> all versions

    def publish(self, item: MarketplaceItem) -> MarketplaceItem:
        """Publish a new item to the marketplace."""
        existing = self._items.get(item.name)
        if existing:
            # New version
            version_key = f"{item.name}:{item.version}"
            self._versions.setdefault(version_key, []).append(item)
        else:
            # First publish
            self._items[item.name] = item
            self._versions[item.name] = [item]

        logger.info(f"Published {item.item_type.value} '{item.name}' v{item.version}")
        return item

    def discover(self, query: str | None = None, item_type: ItemType | None = None, tags: list[str] | None = None) -> list[dict[str, Any]]:
        """Discover items by query, type, and tags."""
        results = list(self._items.values())

        if query:
            q = query.lower()
            results = [i for i in results if q in i.name.lower() or q in i.description.lower() or any(q in c.lower() for c in i.capabilities)]

        if item_type:
            results = [i for i in results if i.item_type == item_type]

        if tags:
            results = [i for i in results if any(t in i.tags for t in tags)]

        # Only return approved items for normal discovery
        results = [i for i in results if i.approval_status == ApprovalStatus.APPROVED]

        return [i.to_dict() for i in results]

    def get_item(self, item_id: str) -> MarketplaceItem | None:
        return self._items.get(item_id)

    def get_item_by_name(self, name: str) -> MarketplaceItem | None:
        for item in self._items.values():
            if item.name == name:
                return item
        return None

    def list_all(self, include_unapproved: bool = False) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if not include_unapproved:
            items = [i for i in items if i.approval_status == ApprovalStatus.APPROVED]
        return [i.to_dict() for i in items]

    def update_status(self, item_id: str, status: ApprovalStatus) -> bool:
        item = self._items.get(item_id)
        if item:
            item.approval_status = status
            logger.info(f"Marketplace item {item.name} status -> {status.value}")
            return True
        return False