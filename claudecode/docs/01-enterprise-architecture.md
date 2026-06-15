# 01 — Enterprise Architecture

## 1. Architectural style

Atlas is a **three-plane, control/data-plane-separated platform** modeled on the way modern
service meshes and cloud control planes are built, adapted for AI agents and MCP.

- **Agent Plane** — where reasoning happens. Agent runtimes, the orchestrator, and specialized
  agents. Stateless and horizontally scalable. Trusts nothing; asks the control plane for
  everything.
- **Control Plane** — the brain. Registry/discovery, policy, identity, context, observability,
  marketplace. The source of truth for *what exists, who may use it, and under what rules*.
- **Data Plane** — the **MCP Gateway** fleet plus the **MCP Server fleet**. The gateway is the
  enforced choke point; the servers are the federated adapters to real systems.

Separating planes lets us scale reasoning independently from enforcement, and lets business
units own servers without touching platform-wide policy.

## 2. Logical layers (top to bottom)

```
 EXPERIENCE   Slack · Teams · Email · Web Console · IDE · API · Mobile
     │        Thin adapters that translate human intent into "tasks".
     ▼
 AGENT        Agent Runtime · Orchestrator · Specialized Agents · A2A coordination bus
     │        Reason→Act loops; plan & execute DAGs; multi-agent delegation.
     ▼
 MEDIATION    MCP Gateway (authN/Z, redaction, injection screening, rate-limit, audit)
     │        + Model Gateway (LLM routing, caching, guardrails, cost controls)
     ▼
 CONTROL      Capability Registry/Discovery · Policy Engine · Identity & Trust ·
     │        Context Engine · Observability/Audit · Marketplace
     ▼
 CAPABILITY   MCP Server Fleet (federated, per-domain) → real enterprise systems
     │
     ▼
 SYSTEMS      Slack/Teams/Email · Jira/Linear/Asana · GitHub/GitLab/CICD ·
              Confluence/Notion/Wikis · Salesforce/HubSpot/Zendesk ·
              Postgres/Snowflake/BigQuery · AWS/Azure/K8s · HR/Finance/Procurement/Analytics
```

## 3. Component responsibilities

| Component | Responsibility | Key tech |
|---|---|---|
| **Experience adapters** | Capture intent, stream responses, render approvals/citations | Bolt (Slack), Bot Framework (Teams), React console |
| **Agent Runtime** | Execute the reason/act loop in a sandbox; act as MCP client | Claude Agent SDK, gVisor/Firecracker sandbox |
| **Orchestrator** | Decompose tasks into workflow DAGs; saga execution; checkpoint/resume | Temporal (durable execution) |
| **MCP Gateway** | Single enforced policy boundary for all MCP traffic | Envoy + custom MCP filter, Go |
| **Model Gateway** | Route/cache LLM calls, apply I/O guardrails, enforce cost budgets | LiteLLM-style proxy |
| **Capability Registry** | Catalog of servers/tools, metadata, versions, semantic index | Postgres + OpenSearch + vector index |
| **Policy Engine** | ABAC/RBAC decisions, policy-as-code, approval routing | OPA/Rego + Cedar |
| **Identity & Trust** | Workload identity, on-behalf-of token exchange, secrets | SPIFFE/SPIRE, OAuth 2.0 TE (RFC 8693), Vault |
| **Context Engine** | Assemble/compress/rank context; manage agent memory | Redis + vector store + summarizer models |
| **Observability** | Traces, metrics, logs, cost, security events | OpenTelemetry, Prometheus, Grafana, SIEM |
| **Marketplace** | Publish/discover/version/certify tools, servers, agents, workflows | Portal + CI certification pipeline |

## 4. Data classification & domains

Every capability and data flow is tagged with the enterprise data-classification taxonomy.
This tag drives policy, redaction, residency, and audit.

| Class | Examples | Default agent posture |
|---|---|---|
| **Public** | Public docs, marketing | Freely readable |
| **Internal** | Most Jira/Confluence/Slack | Readable by employees' agents within scope |
| **Confidential** | Revenue, source code, customer PII | Scoped, redacted, logged; some actions need approval |
| **Restricted** | HR/comp data, M&A, regulated PHI | Default-deny; explicit grant + break-glass + dual control |

## 5. Trust boundaries

```
[ Human user ]──auth──>[ Experience ]──>[ Agent Runtime (untrusted reasoning) ]
                                              │  cannot mint credentials, cannot reach systems directly
                                              ▼
                                     [ MCP Gateway ]  ◄── THE trust boundary
                                              │  mints scoped, on-behalf-of tokens; enforces policy
                                              ▼
                                     [ MCP Servers ]──>[ Enterprise systems ]
```

Key invariant: **the agent runtime is treated as untrusted**. Even if its reasoning is
hijacked by prompt injection, it can only request capabilities the gateway will authorize for
*this user, this workflow, right now*. The blast radius of a compromised agent is bounded by
policy, not by the agent's good behavior.

## 6. Build vs. buy

- **Buy/adopt:** IdP (Okta/Entra), Temporal, OPA, SPIRE, Vault, OpenSearch, Prometheus/Grafana,
  service mesh, SIEM, vector DB.
- **Build (platform IP):** MCP Gateway MCP-aware filter, Capability Registry + semantic
  discovery, Context Engine, governance/approval workflows, marketplace certification pipeline,
  agent SDK conventions.

This keeps us focused on the genuinely novel surface — *governed MCP at enterprise scale* —
while standing on proven infrastructure for the commodity parts.
