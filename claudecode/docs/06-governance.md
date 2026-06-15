# 06 — Governance Framework

> Governance is the set of controls that decide **whether an agent may do a thing**, route
> **human approval** when judgment is required, and produce the **audit trail** that proves what
> happened. In Atlas it is centralized in the **Policy Engine** and enforced at the **Gateway**.

## 1. Policy-as-code

All governance rules are version-controlled, reviewed, and tested like software. Atlas uses
**OPA/Rego** (and Cedar for entity-relationship policies) evaluated by the Policy Engine. Policies
are evaluated on **every** tool call and many context operations.

```rego
# package atlas.authz — illustrative
package atlas.authz

default decision = {"allow": false, "reason": "no matching policy"}

# Read tools on internal data: allow if caller has the scope and is in scope of the project
decision = {"allow": true} {
  input.tool.sideEffect == "read"
  input.tool.classification == "internal"
  required_scopes_satisfied
}

# Expense approvals above a threshold: never auto-approve — require human
decision = {"allow": false, "requireApproval": "manager", "reason": "expense over limit"} {
  input.tool.name == "finance.approve_expense"
  input.args.amount > data.limits.expense_auto_approve   # e.g. 1000 USD
}

# Restricted HR data: default deny unless explicit grant + break-glass
decision = {"allow": false, "reason": "restricted HR data"} {
  input.tool.classification == "restricted"
  input.tool.domain == "hr"
  not has_breakglass_grant
}
```

Reference implementation: [`reference-implementation/policy`](../reference-implementation/policy).

## 2. The governance decision model

Every governed action resolves to one of four outcomes:

| Outcome | Meaning | Example |
|---|---|---|
| **ALLOW** | Proceed; logged | Read a public Confluence page |
| **DENY** | Refuse; logged with reason | Access restricted HR comp data |
| **APPROVE** | Pause; route to a human approver; resume on approval | Deploy to production |
| **TRANSFORM** | Allow with modification (redact / down-scope / rate-limit) | Return customer record with PII masked |

`TRANSFORM` is what lets the platform be useful *and* safe — e.g., a Sales agent can read a
customer record but the gateway redacts SSNs before the data reaches the model.

## 3. Tool approval (governing what tools *exist*)

Distinct from runtime authorization: before a tool can be used by anyone, it is **approved into
the platform** via the marketplace certification pipeline ([11-marketplace](11-marketplace.md)):
security review, scope minimization review, data-class assignment, owner sign-off. This is
supply-side governance — controlling the catalog itself.

## 4. Capability restrictions

Restrictions are expressed declaratively and composed at evaluation time from multiple sources
(narrowest wins):

```
effective_permission = intersect(
    user_grants,          # what the human may do
    agent_profile,        # what this agent type may do
    team_policy,          # business-unit overlays
    data_class_rules,     # classification-driven limits
    global_guardrails     # platform-wide hard limits (never overridable)
)
```

**Global guardrails** are non-overridable hard stops, e.g.:
- Agents may never `DELETE` production databases.
- Agents may never disable security controls or audit logging.
- Agents may never exfiltrate `Restricted` data to external destinations.
- Agents may never approve their own or another agent's pending approval.

## 5. Human-in-the-loop approval workflows

When policy returns `APPROVE`, the action is **paused durably** (in the Orchestrator) and routed
to the right human:

```
agent action ──policy: APPROVE──▶ Approval Service
                                      │  build approval request: who/what/why/risk/diff
                                      ▼
                          route to approver(s) by policy:
                          ── manager (expenses)   ── data owner (restricted data)
                          ── on-call SRE (prod)   ── dual-control (high-risk: 2 approvers)
                                      │
              ┌───────────────────────┼───────────────────────┐
           approve                  deny                    timeout
              │                       │                        │
        resume workflow         abort + log             escalate/expire + log
```

Properties:
- **Rich context for the approver:** the request shows the exact action, arguments, the diff/
  effect, the originating user and business justification, risk score, and relevant citations —
  delivered in Slack/Teams/console with one-click approve/deny.
- **Durable & resumable:** approvals can take minutes or days; the workflow checkpoints and
  resumes exactly where it paused ([09-reliability](09-reliability.md)).
- **Dual control** for the highest-risk actions (two distinct approvers, segregation of duties).
- **Time-boxed:** approvals expire; expired ones fail closed.
- **Agents cannot approve.** Approval is an irreducibly human (or another system's) act; the
  global guardrail forbids an agent from satisfying an approval gate.

## 6. The three canonical guardrail examples (from requirements)

| Requirement | How Atlas enforces it |
|---|---|
| *Agents cannot approve expenses above limits* | Policy: `finance.approve_expense` with `amount > limit` → `DENY` to the agent and route to a human manager (`APPROVE`). The agent literally cannot satisfy the gate. |
| *Agents cannot access restricted HR data* | Data-class `restricted` + domain `hr` → default `DENY`; access needs explicit time-boxed grant + break-glass + audit. Even then, `TRANSFORM` may redact. |
| *Agents cannot execute production changes without approval* | `*.deploy_production`, `*.irreversible` on prod → `APPROVE` routed to on-call SRE with dual-control; global guardrail blocks auto-execution. |

## 7. Audit logging

Every governed event emits an **immutable, tamper-evident audit record**:

```jsonc
{
  "ts": "2026-06-15T10:04:11Z",
  "traceId": "0af7651916cd43dd8448eb211c80319c",
  "actor": { "user": "u/jdoe", "agent": "engineering-incident-agent@2.1.0", "onBehalfOf": "u/jdoe" },
  "workflow": "wf/phoenix-investigation/8842",
  "action": { "tool": "cicd.deploy_production", "args_hash": "sha256:...", "classification": "confidential" },
  "decision": { "outcome": "APPROVE", "policy": "atlas.authz/prod-deploy", "approver": "u/sre-oncall", "approvedAt": "..." },
  "result": { "status": "success", "latencyMs": 820 },
  "data_touched": ["service:checkout", "env:prod"]
}
```

- **Append-only & hash-chained** (each record references the prior hash) so tampering is
  detectable; mirrored to WORM storage and the SIEM.
- **Complete attribution:** every record ties an action to (user, agent, workflow, policy
  decision, data touched). This is the backbone of compliance ([14-production-readiness](14-production-readiness.md))
  and incident forensics.
- **Queryable** for audit reports, and **streamed** to detection rules for real-time security
  alerts ([10-observability](10-observability.md)).

## 8. Compliance mapping (SOC2 / GDPR / HIPAA-style)

| Regime | Atlas mechanism |
|---|---|
| **SOC2** | Policy-as-code change control, immutable audit, least-privilege, access reviews, monitoring/alerting, vendor (server) certification. |
| **GDPR** | Data-class tagging, purpose limitation via scopes, regional residency routing, right-to-erasure (purges episodic memory + derived artifacts), DPIA support via lineage. |
| **HIPAA-style (PHI)** | `Restricted` class default-deny, minimum-necessary via `TRANSFORM` redaction, BAA-gated servers, encryption in transit/at rest, full access logging, break-glass with review. |
| **Enterprise audit** | Hash-chained audit lake, per-action lineage, exportable evidence packs, segregation of duties via dual-control. |

Governance is intentionally **centralized in policy, enforced at the gateway, recorded in audit**
— three layers that together make agent behavior provably bounded.
