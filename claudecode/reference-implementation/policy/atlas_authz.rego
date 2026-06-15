# Atlas authorization policy (policy-as-code, docs/06 + docs/07).
#
# Evaluated by the Policy Engine on EVERY tool call, on the ACTUAL ARGS. Resolves to one of four
# outcomes: allow | deny | approve | transform. Narrowest wins; global guardrails are a hard floor
# that no overlay can lift.
#
# `data.*` documents below come from the control plane (limits, role->scope maps, grants).

package atlas.authz

import future.keywords.if
import future.keywords.in

# ---- default: deny (fail closed) ----------------------------------------------------------
default decision := {"allow": false, "outcome": "deny", "reason": "no matching policy", "policy_id": "default-deny"}

# ---- GLOBAL GUARDRAILS (non-overridable hard stops, docs/06 §4) ---------------------------
# An agent may never satisfy an approval gate (no self-approval, docs/06 §5).
decision := d if {
    input.tool.name in {"finance.approve_expense", "approvals.approve"}
    input.principal.agent != ""                      # the caller is an agent
    not input.args.human_approver                    # ...with no human in the loop
    input.args.amount > data.limits.expense_auto_approve
    d := {"allow": false, "outcome": "approve", "approver": "manager",
          "reason": "expense over auto-approve limit requires a human manager",
          "policy_id": "guardrail/expense-limit"}
}

# Restricted HR data: default-deny unless an explicit, unexpired break-glass grant exists.
decision := d if {
    input.tool.classification == "restricted"
    input.tool.domain == "hr"
    not has_breakglass_grant
    d := {"allow": false, "outcome": "deny",
          "reason": "restricted HR data requires explicit break-glass grant",
          "policy_id": "guardrail/restricted-hr"}
}

# Production changes: never auto-execute; route to on-call with dual control.
decision := d if {
    is_production_change
    d := {"allow": false, "outcome": "approve", "approver": "sre-oncall", "dualControl": true,
          "reason": "production change requires human approval (dual control)",
          "policy_id": "guardrail/prod-change"}
}

# ---- NORMAL AUTHORIZATION -----------------------------------------------------------------
# Reads on internal data: allow if the principal holds the required scopes and is in scope.
decision := d if {
    input.tool.sideEffect == "read"
    input.tool.classification in {"public", "internal"}
    required_scopes_satisfied
    d := {"allow": true, "outcome": "allow", "reason": "authorized read",
          "policy_id": "authz/read-internal"}
}

# Confidential reads: allow but TRANSFORM (redact PII) before returning to the model.
decision := d if {
    input.tool.sideEffect == "read"
    input.tool.classification == "confidential"
    required_scopes_satisfied
    d := {"allow": true, "outcome": "transform", "transform_class": "confidential",
          "reason": "authorized read with PII redaction",
          "policy_id": "authz/read-confidential-redact"}
}

# Writes: allowed only for sufficiently autonomous agents with scope; else require approval.
decision := d if {
    input.tool.sideEffect == "write"
    required_scopes_satisfied
    input.principal.autonomy == "autonomous"
    not input.tool.requiresApproval
    d := {"allow": true, "outcome": "allow", "reason": "authorized write (autonomous)",
          "policy_id": "authz/write-autonomous"}
}

decision := d if {
    input.tool.sideEffect == "write"
    required_scopes_satisfied
    input.principal.autonomy != "autonomous"
    d := {"allow": false, "outcome": "approve", "approver": "owner",
          "reason": "write requires human approval for supervised agent",
          "policy_id": "authz/write-supervised"}
}

# ---- helpers ------------------------------------------------------------------------------
# The principal's effective scopes must cover every scope the tool requires (least privilege).
required_scopes_satisfied if {
    every s in input.tool.scopes {
        s in input.principal.user_scopes
    }
}

is_production_change if {
    input.tool.sideEffect in {"write", "irreversible"}
    contains(input.tool.name, "deploy_production")
}
is_production_change if {
    input.args.environment == "prod"
    input.tool.sideEffect == "irreversible"
}

has_breakglass_grant if {
    g := data.grants[_]
    g.principal == input.principal.user
    g.capability == input.tool.name
    g.breakGlass == true
    g.expiresAt > input.now
}
