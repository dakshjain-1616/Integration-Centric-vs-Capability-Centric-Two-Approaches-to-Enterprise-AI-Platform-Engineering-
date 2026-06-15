"""
Atlas Policy Engine wrapper (docs/06, docs/07).

In production this is OPA evaluating `atlas_authz.rego` with policy bundles pushed to each gateway
pod (sub-ms, local, no central RPC on the hot path — docs/13 §3). This module shows the decision
contract the gateway depends on, plus a small pure-Python evaluator that mirrors the Rego rules so
the reference implementation runs without an OPA dependency.

The four-outcome decision model (docs/06 §2): ALLOW | DENY | APPROVE | TRANSFORM.
"""
from __future__ import annotations

import dataclasses
import enum
from typing import Optional


class Outcome(enum.Enum):
    ALLOW = "allow"
    DENY = "deny"
    APPROVE = "approve"        # pause, route to a human
    TRANSFORM = "transform"    # allow with redaction / down-scope


@dataclasses.dataclass(frozen=True)
class Decision:
    outcome: Outcome
    reason: str
    policy_id: str
    approver: Optional[str] = None
    dual_control: bool = False
    transform_class: Optional[str] = None

    @staticmethod
    def allow(policy_id: str, reason: str = "authorized") -> "Decision":
        return Decision(Outcome.ALLOW, reason, policy_id)

    @staticmethod
    def deny(reason: str, policy_id: str = "deny") -> "Decision":
        return Decision(Outcome.DENY, reason, policy_id)


class PolicyEngine:
    """Mirror of atlas_authz.rego for the runnable reference (real impl delegates to OPA)."""

    def __init__(self, limits: dict, grants: list[dict]):
        self.limits = limits          # e.g. {"expense_auto_approve": 1000}
        self.grants = grants          # active access/break-glass grants ledger

    def decide(self, inp: dict) -> Decision:
        tool, p, args = inp["tool"], inp["principal"], inp.get("args", {})

        # ---- GLOBAL GUARDRAILS first (non-overridable, docs/06 §4) ----
        if tool["name"] in {"finance.approve_expense", "approvals.approve"}:
            if p.get("agent") and not args.get("human_approver"):
                if args.get("amount", 0) > self.limits.get("expense_auto_approve", 1000):
                    return Decision(Outcome.APPROVE, "expense over limit needs a human manager",
                                    "guardrail/expense-limit", approver="manager")

        if tool["classification"] == "restricted" and tool["domain"] == "hr":
            if not self._has_breakglass(p["user"], tool["name"], inp.get("now", 0)):
                return Decision.deny("restricted HR data requires break-glass grant",
                                     "guardrail/restricted-hr")

        if self._is_prod_change(tool, args):
            return Decision(Outcome.APPROVE, "production change requires human approval",
                            "guardrail/prod-change", approver="sre-oncall", dual_control=True)

        # ---- NORMAL AUTHORIZATION ----
        if not self._scopes_satisfied(tool, p):
            return Decision.deny("missing required scopes (least privilege)", "authz/scope")

        if tool["sideEffect"] == "read":
            if tool["classification"] in {"public", "internal"}:
                return Decision.allow("authz/read-internal")
            if tool["classification"] == "confidential":
                return Decision(Outcome.TRANSFORM, "authorized read with PII redaction",
                                "authz/read-confidential-redact", transform_class="confidential")

        if tool["sideEffect"] == "write":
            if p.get("autonomy") == "autonomous" and not tool.get("requiresApproval"):
                return Decision.allow("authz/write-autonomous", "authorized write")
            return Decision(Outcome.APPROVE, "write requires human approval",
                            "authz/write-supervised", approver="owner")

        # irreversible & everything else: fail closed
        return Decision.deny("no matching allow policy (fail closed)", "default-deny")

    # ---- helpers ----
    def _scopes_satisfied(self, tool: dict, p: dict) -> bool:
        return set(tool["scopes"]).issubset(set(p["user_scopes"]))

    def _is_prod_change(self, tool: dict, args: dict) -> bool:
        if tool["sideEffect"] in {"write", "irreversible"} and "deploy_production" in tool["name"]:
            return True
        return args.get("environment") == "prod" and tool["sideEffect"] == "irreversible"

    def _has_breakglass(self, user: str, capability: str, now: float) -> bool:
        return any(
            g["principal"] == user and g["capability"] == capability
            and g.get("breakGlass") and g.get("expiresAt", 0) > now
            for g in self.grants
        )
