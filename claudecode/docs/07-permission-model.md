# 07 — Permission Model

> A layered model combining **RBAC** (who you are) with **ABAC** (the attributes of the action,
> data, and context), reduced to a least-privilege, just-in-time grant at the gateway.

## 1. The five permission dimensions

| Dimension | Question it answers | Source |
|---|---|---|
| **User permissions** | What may *this person* do? | IdP entitlements + grants |
| **Role permissions** | What may someone in *this role* do? | RBAC role definitions |
| **Team permissions** | What may *this business unit* do, and what local rules apply? | Team policy overlays |
| **Tool permissions** | What does *this tool* require, and what side effects does it have? | Capability manifest (scopes, side-effect, classification) |
| **Data permissions** | Who may touch data of *this classification / record*? | Data-class rules + record-level ACLs |

The **effective permission** for any action is the **intersection** of all five (narrowest wins),
as in [06-governance §4](06-governance.md#4-capability-restrictions). An agent acts **on behalf of
a user** and can never exceed that user's own permissions.

## 2. Subjects: humans *and* agents

Two kinds of principals, bound together at runtime:

- **Human principal** — from the IdP (OIDC), carries entitlements, roles, team, data clearances.
- **Agent principal** — a workload identity (SPIFFE SVID) for the agent profile, carries the
  profile's allowed servers/tools and autonomy.

At execution the gateway evaluates the **delegated principal**: *agent X acting on behalf of user
Y*. The grant is `min(user_Y, agent_X_profile, team, data_class, global_guardrails)`. This is why
a compromised agent cannot escalate — it is forever capped by the human it serves.

## 3. Scopes (the tool-permission currency)

Tools declare required **scopes** (`jira:read`, `snowflake:read:analytics`,
`finance:approve:expense`). Scopes are:
- **Fine-grained & resource-qualified** (`snowflake:read:analytics` not `snowflake:*`).
- **Side-effect-typed** (read / write / irreversible) so policy can treat them differently.
- **Mapped to roles & grants** so the platform can answer "who can call this tool?" and
  "what can this user's agent do?" from the registry + IdP.

## 4. On-behalf-of (OBO) token exchange

The mechanism that turns "agent X for user Y" into a **scoped, short-lived credential** the MCP
server accepts:

```
1. User authenticates to Experience layer (OIDC) → user identity token
2. Agent runtime authenticates to Gateway with its SVID (mTLS) + the user token
3. For a specific tool call, Gateway performs OAuth 2.0 Token Exchange (RFC 8693):
     subject = user Y, actor = agent X, requested scope = EXACTLY the tool's scopes
   → mints a short-lived (e.g. 5-min) access token, audience = the target MCP server,
     down-scoped to the single operation
4. Gateway calls the MCP server with that token over mTLS
5. Token expires; nothing reusable leaks into the agent runtime
```

Key properties: **least privilege** (one operation's scope, not a broad grant), **short TTL**
(minimizes replay), **audience-bound** (usable only against the intended server), **never held by
the agent** (the gateway brokers it). Secrets/long-lived credentials live in **Vault**, only the
gateway dereferences them.

## 5. Least privilege by default

- Agent profiles start with **zero** server access; capabilities are added explicitly and
  reviewed.
- Scopes are the **minimum** the tool needs; broad scopes are rejected in certification.
- Discovery **hides** tools the principal can't use, so least privilege also shapes what the
  agent can even see ([05-tool-discovery](05-tool-discovery.md)).
- Data defaults: `Restricted` is deny-by-default; `Confidential` is allow-with-`TRANSFORM`
  (redaction); `Internal` allow-in-scope; `Public` open.

## 6. Temporary / just-in-time access grants

Standing access is the enemy. Atlas favors **JIT grants**:

```yaml
kind: AccessGrant
metadata: { id: grant-9931 }
spec:
  principal: { agent: "ops-agent", onBehalfOf: "u/jdoe" }
  capability: "hr.read_employee_record"
  scopeQualifier: { employeeId: "e/4471" }     # one record, not all
  reason: "leave-of-absence case #LOA-220"
  approvedBy: "u/hr-data-owner"
  notBefore: "2026-06-15T10:00Z"
  expiresAt:  "2026-06-15T11:00Z"               # 1-hour window
  breakGlass: false
  audit: required
```

- **Time-boxed** (auto-expires), **purpose-bound** (reason recorded), **resource-qualified**
  (one record/project), **approved** by the data owner, **fully audited**.
- **Break-glass** grants (emergencies) are allowed for some `Restricted` data but trigger
  mandatory post-hoc review and heightened alerting.

## 7. Roles, teams, and inheritance

```
Global guardrails  (hard floor — never overridable)
        ▲ intersect
Data-class rules   (classification-driven)
        ▲ intersect
Team policy        (business-unit overlay; can only RESTRICT, not widen, beyond role)
        ▲ intersect
Role permissions   (RBAC: engineer, sales-rep, finance-approver, ...)
        ▲ intersect
User grants + JIT  (individual entitlements + temporary grants)
```

Overlays may **only narrow**, never widen — a team cannot grant its agents more than the role +
global rules permit. This makes the model safe to delegate to business units.

## 8. Auditability

Every grant, every token exchange, every effective-permission decision is logged with full
attribution ([06-governance §7](06-governance.md#7-audit-logging)). The platform can answer, at
any time and historically:
- *What can user U's agents do right now?* (effective permission snapshot)
- *Who can call tool T?* (reverse lookup via scopes/roles)
- *Who accessed record R, when, via which agent and approval?* (data-access lineage)
- *Which grants are active / expiring / were break-glass?* (grant ledger + access reviews)

Periodic **access reviews** (SOC2) are generated automatically from the grant ledger and require
owner re-attestation; stale grants auto-expire.
