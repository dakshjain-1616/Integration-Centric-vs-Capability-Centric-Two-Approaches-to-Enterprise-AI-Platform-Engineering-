"""Marketplace data models for agents, tools, and workflows."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ItemType(str, Enum):
    AGENT = "agent"
    TOOL = "tool"
    WORKFLOW = "workflow"
    SERVER = "server"


class ApprovalStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class MarketplaceItem:
    """An item published to the marketplace (agent, tool, workflow, or server)."""
    id: str = ""
    item_type: ItemType = ItemType.TOOL
    name: str = ""
    description: str = ""
    version: str = "1.0.0"
    author: str = ""
    team: str = ""
    business_unit: str = ""
    tags: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    configuration: dict[str, Any] = field(default_factory=dict)
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT
    documentation_url: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    source_url: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"item_{uuid.uuid4().hex[:12]}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "item_type": self.item_type.value,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "author": self.author,
            "team": self.team,
            "business_unit": self.business_unit,
            "tags": self.tags,
            "capabilities": self.capabilities,
            "approval_status": self.approval_status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }