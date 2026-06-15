"""Policy engine — evaluates tool calls against policies (allow/deny/require_approval)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

logger = logging.getLogger("neo_mcp.governance.policy_engine")


class PolicyEffect(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


class PolicyCondition(str, Enum):
    TOOL_NAME = "tool_name"
    TOOL_SERVER = "tool_server"
    USER_ROLE = "user_role"
    USER_TEAM = "user_team"
    RESOURCE_TYPE = "resource_type"
    TOOL_PARAMETER = "tool_parameter"
    TIME_RESTRICTION = "time_restriction"
    COST_THRESHOLD = "cost_threshold"
    DATA_SENSITIVITY = "data_sensitivity"


@dataclass
class Policy:
    """A policy rule with conditions and an effect."""
    id: str = ""
    name: str = ""
    description: str = ""
    effect: PolicyEffect = PolicyEffect.ALLOW
    conditions: dict[PolicyCondition, str] = field(default_factory=dict)
    priority: int = 0  # Higher = evaluated first
    enabled: bool = True
    require_approval_role: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"pol_{uuid.uuid4().hex[:8]}"

    def matches(self, context: dict[str, Any]) -> bool:
        """Check if this policy applies to the given context."""
        for condition, expected in self.conditions.items():
            actual = context.get(condition.value)
            if condition == PolicyCondition.TOOL_PARAMETER:
                # Expected format: "param_name:value"
                if ":" in expected:
                    param_name, param_value = expected.split(":", 1)
                    params = context.get("tool_params", {})
                    if params.get(param_name) != param_value:
                        return False
            elif condition == PolicyCondition.TIME_RESTRICTION:
                # Expected format: "HH:MM-HH:MM" (business hours)
                current_hour = datetime.now(timezone.utc).hour
                try:
                    start, end = expected.split("-")
                    start_h = int(start.split(":")[0])
                    end_h = int(end.split(":")[0])
                    if not (start_h <= current_hour < end_h):
                        return False
                except (ValueError, IndexError):
                    pass
            elif actual != expected:
                return False
        return True


@dataclass
class PolicyEvaluation:
    """Result of evaluating a tool call against policies."""
    allowed: bool
    effect: PolicyEffect
    policy: Policy | None
    requires_approval: bool = False
    approval_id: str | None = None
    reason: str = ""


class PolicyEngine:
    """Evaluates tool calls against a set of policies.

    Evaluation order:
    1. All DENY policies are checked first (deny by default)
    2. ALLOW policies are checked next
    3. REQUIRE_APPROVAL policies are checked last
    4. If no policy matches, default behavior is DENY
    """

    def __init__(self) -> None:
        self._policies: list[Policy] = []
        self._approval_callbacks: dict[str, Callable] = {}

    def add_policy(self, policy: Policy) -> None:
        """Add a policy to the engine."""
        self._policies.append(policy)
        self._policies.sort(key=lambda p: p.priority, reverse=True)
        logger.info(f"Added policy: {policy.name} ({policy.effect.value})")

    def remove_policy(self, policy_id: str) -> bool:
        self._policies = [p for p in self._policies if p.id != policy_id]
        return True

    def evaluate(self, context: dict[str, Any]) -> PolicyEvaluation:
        """Evaluate a tool call against all enabled policies.

        Args:
            context: Dict with keys matching PolicyCondition values
                     e.g., {"tool_name": "create_issue", "user_role": "admin", ...}

        Returns:
            PolicyEvaluation with the result
        """
        deny_policies = [p for p in self._policies if p.enabled and p.effect == PolicyEffect.DENY]
        allow_policies = [p for p in self._policies if p.enabled and p.effect == PolicyEffect.ALLOW]
        approval_policies = [p for p in self._policies if p.enabled and p.effect == PolicyEffect.REQUIRE_APPROVAL]

        # Check deny policies first (explicit deny overrides everything)
        for policy in deny_policies:
            if policy.matches(context):
                return PolicyEvaluation(
                    allowed=False,
                    effect=PolicyEffect.DENY,
                    policy=policy,
                    reason=f"Denied by policy: {policy.name}",
                )

        # Check require_approval policies
        for policy in approval_policies:
            if policy.matches(context):
                approval_id = f"apr_{uuid.uuid4().hex[:12]}"
                return PolicyEvaluation(
                    allowed=False,
                    effect=PolicyEffect.REQUIRE_APPROVAL,
                    policy=policy,
                    requires_approval=True,
                    approval_id=approval_id,
                    reason=f"Requires approval by {policy.require_approval_role or 'admin'}",
                )

        # Check allow policies
        for policy in allow_policies:
            if policy.matches(context):
                return PolicyEvaluation(
                    allowed=True,
                    effect=PolicyEffect.ALLOW,
                    policy=policy,
                    reason=f"Allowed by policy: {policy.name}",
                )

        # Default: deny
        return PolicyEvaluation(
            allowed=False,
            effect=PolicyEffect.DENY,
            policy=None,
            reason="No matching policy — denied by default",
        )

    def register_approval_callback(self, approval_id: str, callback: Callable) -> None:
        """Register a callback for an approval request."""
        self._approval_callbacks[approval_id] = callback

    async def resolve_approval(self, approval_id: str, approved: bool) -> bool:
        """Resolve an approval request."""
        callback = self._approval_callbacks.get(approval_id)
        if callback:
            await callback(approved)
            del self._approval_callbacks[approval_id]
            return True
        return False

    def list_policies(self) -> list[dict[str, Any]]:
        return [
            {
                "id": p.id,
                "name": p.name,
                "effect": p.effect.value,
                "conditions": {k.value: v for k, v in p.conditions.items()},
                "enabled": p.enabled,
                "priority": p.priority,
            }
            for p in self._policies
        ]