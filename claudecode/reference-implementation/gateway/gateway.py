"""
Atlas MCP Gateway — the single enforced policy boundary for all MCP traffic.

Every agent tool call flows through `handle_tool_call`. The gateway is where identity,
authorization, least-privilege credential minting (OBO), prompt-injection screening, DLP/egress
control, response redaction, and immutable audit all happen exactly once.

This is illustrative (mocked upstreams, in-memory stores) but the control flow mirrors the design
in docs/02, docs/06, docs/07, docs/08.
"""
from __future__ import annotations

import dataclasses
import enum
import hashlib
import time
from typing import Any, Callable, Optional

from registry import RegistryClient, ToolSpec                 # registry/registry.py
from policy_engine import PolicyEngine, Decision, Outcome      # policy/policy_engine.py
from audit import AuditLog                                     # hash-chained audit sink


# --------------------------------------------------------------------------- principals

@dataclasses.dataclass(frozen=True)
class Principal:
    """The delegated principal: agent X acting on behalf of user Y."""
    user_id: str
    user_scopes: frozenset[str]         # what the human may do (from IdP)
    user_data_clearance: str            # public|internal|confidential|restricted
    agent_id: str
    agent_allowed_servers: frozenset[str]
    agent_denied_tools: frozenset[str]
    agent_autonomy: str                 # read-only|supervised|autonomous
    workflow_id: str


class ApprovalRequired(Exception):
    """Raised to pause the workflow durably and route to a human approver (docs/06 §5)."""
    def __init__(self, decision: Decision):
        self.decision = decision
        super().__init__(decision.reason)


class Denied(Exception):
    pass


# --------------------------------------------------------------------------- the gateway

class MCPGateway:
    def __init__(
        self,
        registry: RegistryClient,
        policy: PolicyEngine,
        audit: AuditLog,
        obo_exchange: Callable[[str, str, frozenset[str]], "OBOToken"],
        server_router: Callable[[str, dict, "OBOToken"], dict],
        injection_screener: Callable[[Any], "ScreenResult"],
        redactor: Callable[[dict, str], dict],
        dlp_checker: Callable[[ToolSpec, dict], "ScreenResult"],
    ):
        self.registry = registry
        self.policy = policy
        self.audit = audit
        self._obo = obo_exchange
        self._route = server_router
        self._screen = injection_screener
        self._redact = redactor
        self._dlp = dlp_checker

    # -- discovery: agents get a POLICY-FILTERED catalog, never the full tool list (docs/05) --
    def list_tools(self, principal: Principal, intent: str | None = None) -> list[ToolSpec]:
        candidates = self.registry.discover(intent) if intent else self.registry.all_active()
        # Filter out anything this principal could not call — unauthorized tools are never
        # even revealed (security + context-budget win, docs/05 §4).
        visible = []
        for tool in candidates:
            d = self.policy.decide(self._policy_input(principal, tool, args={}, dry_run=True))
            if d.outcome is not Outcome.DENY:
                visible.append(tool)
        return visible

    # -- the hot path: every tool call (docs README "How the pieces connect") --
    def handle_tool_call(self, principal: Principal, tool_name: str, args: dict) -> dict:
        t0 = time.monotonic()
        tool = self.registry.describe(tool_name)
        if tool is None:
            raise Denied(f"unknown or retired tool: {tool_name}")

        # 0. profile-level belt-and-suspenders deny (authoritative check is policy, next)
        if tool_name in principal.agent_denied_tools:
            self._audit(principal, tool, args, Decision.deny("agent profile denylist"))
            raise Denied("denied by agent profile")
        if tool.server not in principal.agent_allowed_servers:
            self._audit(principal, tool, args, Decision.deny("server not in agent profile"))
            raise Denied("server not permitted for this agent")

        # 1. AUTHORIZATION — evaluated on the ACTUAL ARGS, not just the tool name (docs/08 §6).
        decision = self.policy.decide(self._policy_input(principal, tool, args))
        if decision.outcome is Outcome.DENY:
            self._audit(principal, tool, args, decision)
            raise Denied(decision.reason)
        if decision.outcome is Outcome.APPROVE:
            self._audit(principal, tool, args, decision)       # log the request itself
            raise ApprovalRequired(decision)                   # orchestrator pauses durably

        # 2. PROMPT-INJECTION screening of inbound args (defense in depth; docs/08 §3)
        screen = self._screen(args)
        if screen.block:
            self._audit(principal, tool, args, Decision.deny(f"injection screen: {screen.reason}"))
            raise Denied("input failed injection screening")

        # 3. DLP / EGRESS control — block sensitive data leaving its classification (docs/08 §5)
        if tool.is_external_egress:
            dlp = self._dlp(tool, args)
            if dlp.block:
                self._audit(principal, tool, args, Decision.deny(f"DLP: {dlp.reason}"))
                raise Denied("DLP blocked outbound data")

        # 4. LEAST-PRIVILEGE credential — mint a short-lived, audience-bound, single-op OBO token.
        #    The agent never holds it; the gateway brokers it (docs/07 §4).
        token = self._obo(principal.user_id, principal.agent_id, tool.required_scopes)

        # 5. ROUTE to the right (region-aware) MCP server and execute.
        try:
            raw = self._route(tool_name, args, token)
            status = "success"
        except Exception as e:                                  # noqa: BLE001 - boundary
            self._audit(principal, tool, args, decision, status="error", err=str(e))
            raise

        # 6. TRANSFORM on the way back — redact per classification before the model ever sees it.
        result = self._redact(raw, tool.classification)
        if decision.outcome is Outcome.TRANSFORM:
            result = self._redact(result, decision.transform_class or tool.classification)

        # 7. Immutable, hash-chained audit with full attribution (docs/06 §7).
        self._audit(principal, tool, args, decision, status=status,
                    latency_ms=int((time.monotonic() - t0) * 1000))

        # Returned content is tagged as untrusted data downstream by the Context Engine.
        return {"trust": "data", "source": tool_name,
                "classification": tool.classification, "content": result}

    # ---- helpers ---------------------------------------------------------------

    def _policy_input(self, p: Principal, tool: ToolSpec, args: dict, dry_run: bool = False) -> dict:
        return {
            "principal": {
                "user": p.user_id, "user_scopes": sorted(p.user_scopes),
                "clearance": p.user_data_clearance, "agent": p.agent_id,
                "autonomy": p.agent_autonomy, "workflow": p.workflow_id,
            },
            "tool": {
                "name": tool.name, "server": tool.server, "domain": tool.domain,
                "sideEffect": tool.side_effect, "classification": tool.classification,
                "scopes": sorted(tool.required_scopes), "requiresApproval": tool.requires_approval,
            },
            "args": args,
            "dry_run": dry_run,
        }

    def _audit(self, p: Principal, tool: ToolSpec, args: dict, decision: Decision,
               status: str = "decided", latency_ms: int = 0, err: Optional[str] = None) -> None:
        self.audit.write({
            "ts": time.time(),
            "actor": {"user": p.user_id, "agent": p.agent_id, "onBehalfOf": p.user_id},
            "workflow": p.workflow_id,
            "action": {"tool": tool.name, "server": tool.server,
                       "args_hash": _hash(args), "classification": tool.classification},
            "decision": {"outcome": decision.outcome.value, "policy": decision.policy_id,
                         "reason": decision.reason, "approver": decision.approver},
            "result": {"status": status, "latencyMs": latency_ms, "error": err},
        })


def _hash(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(repr(sorted(obj.items())).encode()).hexdigest()


# --------------------------------------------------------------------------- value types

@dataclasses.dataclass(frozen=True)
class OBOToken:
    value: str
    audience: str            # the single target MCP server
    scopes: frozenset[str]   # exactly the operation's scopes
    expires_at: float        # short TTL (e.g. now + 300s)


@dataclasses.dataclass(frozen=True)
class ScreenResult:
    block: bool
    reason: str = ""
