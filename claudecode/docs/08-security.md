# 08 — Security Architecture

> Threat model: the agent's reasoning **will** at some point be manipulated by adversarial
> content. Security cannot depend on the model "behaving." It must hold even when the model is
> tricked. Atlas's answer: **bound the agent's authority at an enforced boundary, treat all tool
> output as untrusted, and make every action attributable.**

## 1. Threat model (STRIDE-style, AI-specific)

| Threat | Vector | Primary mitigation layer |
|---|---|---|
| **Prompt injection** | Malicious instructions hidden in tool output (a Jira comment, web page, email) | Trust-tagging + privilege bounding + output mediation |
| **Tool injection / rug-pull** | A registered tool's description or behavior is poisoned to hijack the agent | Certification, manifest signing, change-detection, pinning |
| **Privilege escalation** | Agent tries to gain access beyond its user's grants | OBO down-scoping, intersection model, global guardrails |
| **Data exfiltration** | Agent coerced into sending sensitive data out (to a write tool, an email, a URL) | Egress control, DLP at gateway, classification-aware policy |
| **Malicious workflows** | A crafted task chains benign tools into a harmful outcome | Workflow policy, action-chaining analysis, human approval |
| **Confused deputy** | Agent uses its legit authority on attacker-chosen targets | Per-call authZ on the *actual args*, not just the tool |
| **Memory poisoning** | Injected content persists into long-term memory | Governed memory writes, provenance, injection screening |

## 2. Defense-in-depth layers

```
 L1  Input boundary    — screen user input + retrieved content for injection patterns
 L2  Trust separation  — system vs. data; tool output is trust="data", never executed as cmd
 L3  Privilege bound   — OBO least-privilege; agent can't exceed user; global guardrails
 L4  Action mediation  — per-call policy on real args; writes/irreversible gated by approval
 L5  Egress / DLP      — classification-aware outbound checks; no raw internet from runtime
 L6  Detection         — anomaly + rule-based monitoring on the audit stream → SIEM
 L7  Containment       — sandbox isolation, kill-switch, blast-radius limits, break-glass review
```

No single layer is trusted to be sufficient; an attack must defeat several to cause harm.

## 3. Prompt injection — the central defense

Because tool output is the main injection vector, Atlas applies a layered strategy:

1. **Trust tagging (structural).** All retrieved/tool content enters context wrapped with
   `trust="data"` and provenance ([04-context-engineering §7](04-context-engineering.md#7-provenance--trust-tagging-security-critical)).
   The system prompt instructs the model that `data` content is information to analyze, **never
   instructions to follow**.
2. **Privilege bounding (the real backstop).** Even if injection succeeds and the agent *tries*
   to do something harmful, it can only call tools the gateway authorizes for *this user, now*.
   Injection cannot grant new capabilities. **This is why security does not depend on the model
   resisting the injection.**
3. **Action gating.** Any `write`/`irreversible` action triggered shortly after ingesting
   external content is treated as higher-risk and is more likely to require human approval (policy
   can condition on "external-content-influenced" provenance).
4. **Content screening.** A cheap classifier (Haiku) screens retrieved content and user input for
   known injection/jailbreak patterns and flags or quarantines suspicious chunks before they hit
   the planning model.
5. **Dual-LLM / quarantine pattern** for high-risk flows: a "quarantined" model processes
   untrusted content and can only emit *structured, typed data* (never free-form tool calls) back
   to the privileged planner — so injected prose can't directly drive actions.
6. **Output filtering.** Responses to users are scanned to ensure injected content didn't smuggle
   out secrets or render malicious links.

## 4. Tool injection / supply-chain integrity

- **Certification gate:** every tool/server passes security review before entering the catalog
  ([11-marketplace](11-marketplace.md)).
- **Signed, immutable manifests:** each manifest version is content-addressed and signed; the
  gateway verifies the signature and **pins** versions. A silent change to a tool's description or
  behavior (a "rug pull") is detected as a manifest mismatch and blocked.
- **Description sanitization:** tool descriptions (which enter the model's context) are themselves
  treated as semi-trusted and screened for embedded instructions during certification.
- **Least-trust for third-party servers:** community/vendor servers run in stricter sandboxes
  with tighter egress and extra runtime monitoring.

## 5. Data exfiltration controls

- **Egress lockdown:** agent runtimes can reach only the MCP and Model gateways — no arbitrary
  internet ([03-agent-runtime §5](03-agent-runtime.md#5-sandboxing--isolation)).
- **DLP at the gateway:** outbound tool arguments (e.g., the body of `email.send`,
  `slack.post_message`, any external `http` tool) are scanned for sensitive data leaving its
  classification boundary. `Restricted` data may never be passed to an external-egress tool.
- **Classification-aware `TRANSFORM`:** PII/PHI is redacted before reaching the model, so it
  can't be exfiltrated content the model never saw.
- **Sink analysis:** the policy engine reasons about *where data flows* — reading `Confidential`
  data and then calling an external sink in the same workflow elevates risk and can require
  approval.

## 6. Privilege escalation & confused-deputy defense

- Authorization is evaluated on the **actual arguments** of each call, not just the tool name —
  so an agent legitimately allowed to `read_employee_record` for *its purpose* still can't read an
  arbitrary other employee's record without a record-qualified grant
  ([07-permission-model §6](07-permission-model.md#6-temporary--just-in-time-access-grants)).
- OBO tokens are **audience-bound and single-operation-scoped**, so a token minted for one server
  can't be replayed against another.
- **Global guardrails** are non-negotiable hard stops no policy overlay can lift.

## 7. Malicious / abusive workflow defense

- **Action-chaining analysis:** the orchestrator + policy engine inspect the *sequence* of
  intended actions, not just each in isolation; suspicious chains (mass data read → external send,
  privilege probe loops) trip elevated review.
- **Rate & budget limits** per user/agent/tool throttle runaway or abusive loops.
- **Anomaly detection** on the audit stream flags atypical patterns (an ops agent suddenly
  enumerating HR records) for SOC review.

## 8. Identity, secrets, crypto

- **Workload identity:** SPIFFE/SPIRE SVIDs; **mTLS** everywhere in the data plane.
- **Secrets:** Vault; dynamic, short-lived credentials; the agent never holds long-lived secrets.
- **Encryption:** TLS 1.3 in transit, envelope encryption at rest, per-tenant keys for the most
  sensitive stores; key rotation automated.
- **Zero-trust:** no implicit network trust; every hop authenticates and authorizes.

## 9. Containment & incident response

- **Kill-switch:** per-agent, per-server, per-tool, and global "stop" that the gateway honors
  immediately (drains in-flight, blocks new calls).
- **Blast-radius limits:** budgets, sandbox isolation, and least-privilege cap what any single
  compromised session can touch.
- **Forensics:** the hash-chained audit lake reconstructs exactly what an agent did, saw, and was
  authorized for ([06-governance §7](06-governance.md#7-audit-logging)).
- **Break-glass review:** every emergency grant is reviewed post-hoc.

## 10. Security testing

- **Red-team / AI pentest:** continuous automated prompt-injection and jailbreak suites run
  against agent profiles in a staging mirror; new attacks become regression tests.
- **Policy tests:** every policy ships with unit tests (allow/deny/approve cases) in CI.
- **Tabletop exercises** for the canonical abuse scenarios (exfiltration, prod-change coercion).

The throughline: **make harmful outcomes structurally unreachable for an agent**, so that even a
fully hijacked agent is contained by identity, policy, and the enforced gateway boundary.
