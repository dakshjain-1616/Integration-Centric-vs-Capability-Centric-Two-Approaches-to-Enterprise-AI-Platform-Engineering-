"""Human-in-the-loop approval workflow."""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

logger = logging.getLogger("neo_mcp.governance.approval_workflow")


@dataclass
class ApprovalRequest:
    """A request for human approval of a tool call."""
    id: str = ""
    tool_name: str = ""
    tool_server: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    requested_by: str = ""
    required_role: str = ""
    reason: str = ""
    status: str = "pending"
    approved_by: str | None = None
    approved_at: str | None = None
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str | None = None

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"apr_{uuid.uuid4().hex[:12]}"

    @property
    def is_expired(self) -> bool:
        if self.expires_at:
            expiry = datetime.fromisoformat(self.expires_at)
            return datetime.now(timezone.utc) > expiry
        return False


class ApprovalWorkflow:
    """Manages human-in-the-loop approval workflows.

    When a policy requires approval, this workflow:
    1. Creates an ApprovalRequest
    2. Notifies the required approver role (via callback)
    3. Waits for resolution (approved/rejected)
    4. Returns result to the policy engine
    """

    def __init__(self) -> None:
        self._requests: dict[str, ApprovalRequest] = {}
        self._pending_events: dict[str, asyncio.Event] = {}
        self._notification_callbacks: dict[str, Callable[[ApprovalRequest], None]] = {}

    def create_request(
        self,
        tool_name: str,
        tool_server: str,
        parameters: dict[str, Any],
        requested_by: str,
        required_role: str = "admin",
        reason: str = "",
        timeout_seconds: int = 300,
    ) -> ApprovalRequest:
        """Create a new approval request."""
        request = ApprovalRequest(
            tool_name=tool_name,
            tool_server=tool_server,
            parameters=parameters,
            requested_by=requested_by,
            required_role=required_role,
            reason=reason,
            expires_at=datetime.now(timezone.utc).timestamp() + timeout_seconds,
        )
        self._requests[request.id] = request
        self._pending_events[request.id] = asyncio.Event()

        # Notify approvers
        notify_cb = self._notification_callbacks.get(required_role)
        if notify_cb:
            notify_cb(request)

        logger.info(f"Approval request {request.id}: {requested_by} needs {required_role} approval for {tool_name}")
        return request

    def register_notification_callback(self, role: str, callback: Callable[[ApprovalRequest], None]) -> None:
        """Register a callback for notifying approvers of a given role."""
        self._notification_callbacks[role] = callback

    async def wait_for_resolution(self, request_id: str, timeout: float = 300.0) -> ApprovalRequest:
        """Wait for an approval request to be resolved (with timeout)."""
        event = self._pending_events.get(request_id)
        if not event:
            raise ValueError(f"Unknown request: {request_id}")

        try:
            await asyncio.wait_for(event.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            request = self._requests.get(request_id)
            if request and request.status == "pending":
                request.status = "expired"
                logger.warning(f"Approval request {request_id} expired")

        return self._requests.get(request_id)

    def approve(self, request_id: str, approved_by: str, notes: str = "") -> bool:
        """Approve a pending request."""
        request = self._requests.get(request_id)
        if not request or request.status != "pending":
            return False

        request.status = "approved"
        request.approved_by = approved_by
        request.approved_at = datetime.now(timezone.utc).isoformat()
        request.notes = notes

        event = self._pending_events.get(request_id)
        if event:
            event.set()

        logger.info(f"Approval {request_id} approved by {approved_by}")
        return True

    def reject(self, request_id: str, rejected_by: str, reason: str = "") -> bool:
        """Reject a pending request."""
        request = self._requests.get(request_id)
        if not request or request.status != "pending":
            return False

        request.status = "rejected"
        request.approved_by = rejected_by
        request.approved_at = datetime.now(timezone.utc).isoformat()
        request.notes = reason

        event = self._pending_events.get(request_id)
        if event:
            event.set()

        logger.info(f"Approval {request_id} rejected by {rejected_by}: {reason}")
        return True

    def get_request(self, request_id: str) -> ApprovalRequest | None:
        return self._requests.get(request_id)

    def list_pending(self) -> list[ApprovalRequest]:
        return [r for r in self._requests.values() if r.status == "pending"]

    def list_by_requester(self, requester: str) -> list[ApprovalRequest]:
        return [r for r in self._requests.values() if r.requested_by == requester]