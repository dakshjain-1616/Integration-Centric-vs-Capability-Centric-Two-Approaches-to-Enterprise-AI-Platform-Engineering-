"""Permission manager — resolves RBAC/ABAC permission checks with least privilege."""

from __future__ import annotations

import logging
from typing import Any

from .model import Permission, Role, User, TemporaryGrant, ResourceType, Action

logger = logging.getLogger("neo_mcp.permissions.manager")


class PermissionManager:
    """Central permission resolution manager.

    Supports:
    - RBAC via role-based permission assignment
    - ABAC via condition-based evaluation
    - Least privilege enforcement
    - Temporary grants with expiry
    """

    def __init__(self) -> None:
        self._roles: dict[str, Role] = {}
        self._users: dict[str, User] = {}
        self._grants: dict[str, TemporaryGrant] = {}

    def add_role(self, role: Role) -> None:
        self._roles[role.id] = role
        # Allow lookup by name too
        self._roles[role.name] = role

    def get_role(self, role_id_or_name: str) -> Role | None:
        return self._roles.get(role_id_or_name)

    def add_user(self, user: User) -> None:
        self._users[user.id] = user
        self._users[user.username] = user

    def get_user(self, user_id_or_name: str) -> User | None:
        return self._users.get(user_id_or_name)

    def create_grant(self, grant: TemporaryGrant) -> str:
        """Create a temporary permission grant."""
        self._grants[grant.id] = grant
        logger.info(f"Temporary grant {grant.id} for user {grant.user_id}: {grant.reason}")
        return grant.id

    def _get_effective_permissions(self, user: User) -> list[Permission]:
        """Get all permissions for a user, including inherited from parent roles."""
        effective: list[Permission] = []
        seen_role_ids: set[str] = set()

        def resolve_role(role_id: str) -> None:
            if role_id in seen_role_ids:
                return
            seen_role_ids.add(role_id)
            role = self._roles.get(role_id)
            if role:
                effective.extend(role.permissions)
                for parent_id in role.parent_role_ids:
                    resolve_role(parent_id)

        for role_id in user.roles:
            resolve_role(role_id)

        return effective

    def check_permission(
        self,
        user: User,
        resource_type: ResourceType,
        action: Action,
        resource_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Check if a user has a specific permission.

        Enforces least privilege: user must have an explicit permission grant.
        """
        if not user.enabled:
            return False

        ctx = context or {}
        # Merge user attributes into context for ABAC
        abac_ctx = {**ctx, "team": user.team, "department": user.department, **user.attributes}

        # Check role-based permissions
        effective_perms = self._get_effective_permissions(user)
        for perm in effective_perms:
            if perm.matches(resource_type, action, resource_id, abac_ctx):
                return True

        # Check temporary grants
        for grant in self._grants.values():
            if grant.user_id == user.id and not grant.is_expired and not grant.used:
                for perm in grant.permissions:
                    if perm.matches(resource_type, action, resource_id, abac_ctx):
                        grant.used = True
                        return True

        return False

    def check_permission_by_ids(
        self,
        user_id: str,
        resource_type: ResourceType,
        action: Action,
        resource_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Check permission by user ID."""
        user = self.get_user(user_id)
        if not user:
            return False
        return self.check_permission(user, resource_type, action, resource_id, context)

    def list_user_permissions(self, user_id: str) -> list[dict[str, Any]]:
        """List all effective permissions for a user."""
        user = self.get_user(user_id)
        if not user:
            return []
        perms = self._get_effective_permissions(user)
        return [
            {
                "resource_type": p.resource_type.value,
                "action": p.action.value,
                "resource_id": p.resource_id,
                "conditions": p.conditions,
            }
            for p in perms
        ]


# Pre-built roles
def create_admin_role() -> Role:
    return Role(
        name="admin",
        description="Full administrative access to all resources",
        permissions=[
            Permission(ResourceType.TOOL, Action.ADMIN),
            Permission(ResourceType.SERVER, Action.ADMIN),
            Permission(ResourceType.USER, Action.ADMIN),
            Permission(ResourceType.POLICY, Action.ADMIN),
            Permission(ResourceType.AUDIT_LOG, Action.READ),
        ],
    )


def create_developer_role() -> Role:
    return Role(
        name="developer",
        description="Standard developer with read/write access to dev tools",
        permissions=[
            Permission(ResourceType.TOOL, Action.READ),
            Permission(ResourceType.TOOL, Action.EXECUTE),
            Permission(ResourceType.SERVER, Action.READ),
            Permission(ResourceType.WORKFLOW, Action.READ),
            Permission(ResourceType.WORKFLOW, Action.EXECUTE),
            Permission(ResourceType.AGENT, Action.READ),
        ],
    )


def create_readonly_role() -> Role:
    return Role(
        name="readonly",
        description="Read-only access to tools and servers",
        permissions=[
            Permission(ResourceType.TOOL, Action.READ),
            Permission(ResourceType.SERVER, Action.READ),
            Permission(ResourceType.WORKFLOW, Action.READ),
            Permission(ResourceType.AGENT, Action.READ),
        ],
    )


def create_default_roles() -> dict[str, Role]:
    roles = {}
    for role in [create_admin_role(), create_developer_role(), create_readonly_role()]:
        roles[role.name] = role
    return roles