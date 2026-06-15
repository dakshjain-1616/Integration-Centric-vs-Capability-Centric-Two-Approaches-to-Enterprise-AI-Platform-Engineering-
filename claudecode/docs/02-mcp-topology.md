# 02 — MCP Topology

## 1. The core idea: a federated MCP mesh behind one gateway

Agents are **MCP clients**. They never connect to MCP servers directly. They connect to the
**MCP Gateway**, which presents itself as a single virtual MCP server while transparently
brokering to hundreds of real, federated MCP servers owned by business units.

```
        ┌────────── MCP client (agent) ──────────┐
        │  sees ONE endpoint, ONE token, ONE      │
        │  unified tool list (filtered by policy) │
        └───────────────────┬─────────────────────┘
                            MCP
        ┌───────────────────▼─────────────────────┐
        │              MCP GATEWAY                 │
        │  virtual server  +  broker  +  policy    │
        └───┬─────────┬─────────┬─────────┬────────┘
            │         │         │         │   (mTLS, scoped tokens, per-server pools)
        ┌───▼──┐  ┌───▼──┐  ┌───▼──┐  ┌───▼──┐
        │Slack │  │ Jira │  │GitHub│  │ ...  │   real MCP servers (federated)
        │ MCP  │  │ MCP  │  │ MCP  │  │      │
        └──────┘  └──────┘  └──────┘  └──────┘
```

### Why a gateway/broker rather than direct client→server?
- **One policy boundary.** AuthZ, redaction, audit, rate limiting happen once.
- **One namespace.** Agents see a single, policy-filtered tool catalog. No N×M wiring.
- **Decoupling.** Servers can scale, version, or fail without each agent reconfiguring.
- **Capability filtering.** The gateway hides tools the caller isn't allowed to see (so they
  never even enter the agent's context — both a security and a context-budget win).

## 2. MCP server taxonomy

Three classes of MCP server, by ownership and trust:

| Class | Who builds | Examples | Trust |
|---|---|---|---|
| **Platform servers** | Central platform team | Slack, Jira, GitHub, Confluence, Salesforce, Snowflake, AWS connectors | Certified, high trust |
| **Business-unit servers** | Individual teams | "Phoenix metrics", "Procurement approvals", team-specific internal APIs | Certified via marketplace pipeline |
| **Third-party / community** | Vendors / OSS | Off-the-shelf MCP servers | Sandboxed, lowest trust, extra scrutiny |

All three register the same way (capability manifest) and sit behind the same gateway. Trust
class drives default policy strictness and sandbox isolation level.

## 3. Transport & protocol decisions

- **Agent ↔ Gateway:** MCP over **Streamable HTTP** (the modern MCP transport) with SSE for
  streaming. Stateless-friendly, load-balancer-friendly, supports resumable streams.
- **Gateway ↔ Server:** MCP over Streamable HTTP with **mTLS** (SPIFFE SVIDs). Each hop carries
  a short-lived, narrowly-scoped, on-behalf-of token (see [07-permission-model](07-permission-model.md)).
- **stdio** transport is used only for locally co-located, single-tenant sidecar servers (e.g., a
  developer's IDE plugin); never across the network in production.
- **Protocol version negotiation** happens at connect; the gateway pins minimum versions and can
  shim older servers.

## 4. What an MCP server exposes

Every Atlas MCP server implements the standard MCP surface plus platform conventions:

- **Tools** — actions/queries (`jira.search_issues`, `github.list_commits`, `snowflake.query`).
- **Resources** — addressable read-only context (`confluence://space/PHX/page/123`).
- **Prompts** — reusable, server-curated prompt templates (optional).
- **Capability manifest** (platform extension) — machine-readable metadata for the registry:
  classification, side-effect level, rate limits, required scopes, cost hints, owner, SLA.

```jsonc
// capability manifest (excerpt) — registered with the Capability Registry
{
  "server": "jira",
  "version": "3.4.1",
  "owner": "team-devex",
  "classification": "internal",
  "tools": [
    {
      "name": "jira.search_issues",
      "title": "Search Jira issues (JQL)",
      "sideEffect": "read",           // read | write | irreversible
      "scopes": ["jira:read"],
      "classification": "internal",
      "rateLimit": "100/min/user",
      "costHint": "low",
      "annotations": { "readOnlyHint": true, "idempotentHint": true }
    },
    {
      "name": "jira.transition_issue",
      "title": "Move an issue between statuses",
      "sideEffect": "write",
      "scopes": ["jira:write"],
      "classification": "internal",
      "requiresApproval": false,
      "annotations": { "destructiveHint": false }
    }
  ]
}
```

## 5. Topology at scale: regional federation

For a global, 50k-employee deployment, the mesh is **regionally federated** to honor latency and
data residency:

```
        ┌──────────── GLOBAL CONTROL PLANE (multi-region active/active) ────────────┐
        │  Registry (globally replicated) · Policy (global + regional overlays) ·    │
        │  Identity · Marketplace · Global observability lake                        │
        └───────┬──────────────────────────────┬──────────────────────────────┬─────┘
                │                               │                              │
        ┌───────▼────────┐            ┌─────────▼──────┐             ┌─────────▼──────┐
        │ REGION us-east │            │ REGION eu-west │             │ REGION ap-south│
        │ Gateway fleet  │            │ Gateway fleet  │             │ Gateway fleet  │
        │ Agent runtimes │            │ Agent runtimes │             │ Agent runtimes │
        │ Regional MCP   │            │ Regional MCP   │             │ Regional MCP   │
        │ servers (data  │            │ servers (GDPR  │             │ servers        │
        │ stays in-reg)  │            │ data in-reg)   │             │                │
        └────────────────┘            └────────────────┘             └────────────────┘
```

- The **registry and policy** are global (replicated), so discovery and rules are consistent.
- **Gateways, runtimes, and data-touching servers are regional**, so EU customer data is
  processed by EU servers and never leaves the region. Residency is a policy attribute enforced
  at the gateway (route to in-region server; deny cross-region for `Restricted`/regulated data).

## 6. Connection lifecycle

1. Agent runtime starts → authenticates to gateway with its workload identity (SVID) + the
   user's delegated token.
2. Gateway calls `tools/list` semantics but returns a **policy-filtered** catalog (only tools
   this user+agent may see — see [05-tool-discovery](05-tool-discovery.md)).
3. Agent calls `tools/call`. Gateway authorizes, mints a scoped OBO token, routes to the right
   server (region-aware), streams the result back through sanitization and audit.
4. Idle connections are pooled per (server, region); health checks evict unhealthy upstreams.

## 7. Versioning & lifecycle in the topology

- Servers register **semver** versions. The gateway can route to `latest`, a pinned version, or
  run a **canary** (route 5% of a tool's traffic to v-next).
- Deprecated tools remain discoverable with a `deprecated` flag and sunset date; the registry
  emits warnings to consumers and tracks who still calls them. See
  [05-tool-discovery](05-tool-discovery.md#lifecycle) and [11-marketplace](11-marketplace.md).
