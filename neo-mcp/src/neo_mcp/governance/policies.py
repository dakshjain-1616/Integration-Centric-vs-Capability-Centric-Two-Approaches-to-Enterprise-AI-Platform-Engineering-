"""Pre-built policy definitions for common enterprise scenarios."""

from .policy_engine import Policy, PolicyEffect, PolicyCondition


def create_production_change_policy() -> Policy:
    """Require approval for production changes (write operations on critical systems)."""
    return Policy(
        name="Production Change Approval",
        description="Requires engineering manager approval for production changes",
        effect=PolicyEffect.REQUIRE_APPROVAL,
        conditions={
            PolicyCondition.TOOL_NAME: "execute_query",
            PolicyCondition.USER_ROLE: "developer",
        },
        priority=100,
        require_approval_role="engineering_manager",
    )


def create_data_access_policy(sensitivity: str = "high") -> Policy:
    """Restrict access to sensitive data."""
    return Policy(
        name=f"{sensitivity.title()} Data Access Policy",
        description=f"Restrict access to {sensitivity}-sensitivity data to authorized roles",
        effect=PolicyEffect.DENY,
        conditions={
            PolicyCondition.DATA_SENSITIVITY: sensitivity,
            PolicyCondition.USER_ROLE: "intern",
        },
        priority=90,
    )


def create_allow_read_only_policy() -> Policy:
    """Allow read-only operations for all authenticated users."""
    return Policy(
        name="Allow Read-Only Operations",
        description="Allow read operations for all authenticated users",
        effect=PolicyEffect.ALLOW,
        conditions={
            PolicyCondition.TOOL_NAME: "search_",
        },
        priority=10,
    )


def create_business_hours_policy() -> Policy:
    """Restrict write operations to business hours."""
    return Policy(
        name="Business Hours Write Policy",
        description="Only allow write operations during business hours (9am-5pm UTC)",
        effect=PolicyEffect.DENY,
        conditions={
            PolicyCondition.TIME_RESTRICTION: "17:00-09:00",
        },
        priority=80,
    )


def create_admin_override_policy() -> Policy:
    """Allow admins to bypass restrictions."""
    return Policy(
        name="Admin Override",
        description="Administrators can bypass most restrictions",
        effect=PolicyEffect.ALLOW,
        conditions={
            PolicyCondition.USER_ROLE: "admin",
        },
        priority=200,  # Highest priority = evaluated first
    )


def create_cost_threshold_policy(max_cost: float = 100.0) -> Policy:
    """Require approval for expensive operations."""
    return Policy(
        name=f"Cost Threshold Policy (${max_cost})",
        description=f"Require approval for operations costing over ${max_cost}",
        effect=PolicyEffect.REQUIRE_APPROVAL,
        conditions={
            PolicyCondition.COST_THRESHOLD: str(max_cost),
        },
        priority=70,
        require_approval_role="finance_admin",
    )


def get_default_policies() -> list[Policy]:
    """Return a list of default policies for a new deployment."""
    return [
        create_admin_override_policy(),
        create_allow_read_only_policy(),
        create_data_access_policy("high"),
        create_production_change_policy(),
        create_business_hours_policy(),
        create_cost_threshold_policy(100.0),
    ]