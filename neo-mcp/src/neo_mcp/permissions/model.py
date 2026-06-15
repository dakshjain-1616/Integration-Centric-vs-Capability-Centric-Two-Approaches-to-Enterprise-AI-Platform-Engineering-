"""RBAC/ABAC permission data models."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any


class ResourceType(str, Enum):
    TOOL = "tool"
    SERVER = "server"
    WORKFLOW = "workflow"
    AGENT = "agent"
    MARKETPLACE_ITEM = "marketplace_item"
    POLICY = "policy"
    USER = "user"
    ROLE = "role"
    AUDIT_LOG = "audit_log"
    METRIC = "metric"


class Action(str, Enum):
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    EXECUTE = "execute"
    ADMIN = "admin"


@dataclass
class Permission:
    """A permission granting a specific action on a resource type."""
    resource_type: ResourceType
    action: Action
    resource_id: str | None = None  # None = all resources of this type
    conditions: dict[str, Any] = field(default_factory=dict)  # ABAC conditions

    def matches(self, resource_type: ResourceType, action: Action, resource_id: str | None = None, context: dict[str, Any] | None = None) -> bool:
        if self.resource_type != resource_type:
            return False
        if self.action != action and self.action != Action.ADMIN:
            return False
        if self.resource_id and resource_id and self.resource_id != resource_id:
            return False
        # Check ABAC conditions
        ctx = context or {}
        for key, expected in self.conditions.items():
            actual = ctx.get(key)
            if isinstance(expected, (list, tuple)):
                if actual not in expected:
                    return False
            elif actual != expected:
                return False
        return True


@dataclass
class Role:
    """A named collection of permissions."""
    id: str = ""
    name: str = ""
    description: str = ""
    permissions: list[Permission] = field(default_factory=list)
    parent_role_ids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"role_{uuid.uuid4().hex[:8]}"

    def has_permission(self, resource_type: ResourceType, action: Action, resource_id: str | None = None, context: dict[str, Any] | None = None) -> bool:
        return any(p.matches(resource_type, action, resource_id, context) for p in self.permissions)


@dataclass
class User:
    """A platform user with assigned roles and attributes for ABAC."""
    id: str = ""
    username: str = ""
    email: str = ""
    roles: list[str] = field(default_factory=list)
    team: str = ""
    department: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"user_{uuid.uuid4().hex[:8]}"


@dataclass
class TemporaryGrant:
    """A time-bound permission elevation grant."""
    id: str = ""
    user_id: str = ""
    permissions: list[Permission] = field(default_factory=list)
    reason: str = ""
    granted_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""
    used: bool = False

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"grant_{uuid.uuid4().hex[:8]}"
        if not self.expires_at:
            expiry = datetime.now(timezone.utc) + timedelta(hours=1)
            self.expires_at = expiry.isoformat()

    @property
    def is_expired(self) -> bool:
        try:
            return datetime.now(timezone.utc) > datetime.fromisoformat(self.expires_at)
        except (ValueError, TypeError):
            return True