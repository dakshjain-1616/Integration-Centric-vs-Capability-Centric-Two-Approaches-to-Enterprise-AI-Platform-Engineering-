# 05 — Tool Discovery Framework

> With thousands of tools, you cannot dump every schema into an agent's context — it would
> overflow the window, confuse selection, and leak capabilities. Discovery is **a retrieval
> problem with a policy filter**, not a static tool list.

## 1. The Capability Registry

The registry is the system of record for every MCP server, tool, resource, and prompt. It backs
both **discovery** (agents finding tools) and **governance** (the platform controlling them).

```
┌──────────────────────────── CAPABILITY REGISTRY ────────────────────────────┐
│  Catalog (Postgres)         Search (OpenSearch)        Semantic (vector DB)   │
│  ── servers, tools,         ── keyword/BM25 over       ── embeddings of        │
│     versions, manifests        names+descriptions         tool descriptions    │
│  ── owners, SLAs,           ── faceted filters            for intent matching  │
│     classifications            (domain, side-effect)                           │
│                                                                               │
│  APIs:  register · deprecate · search · describe · resolveVersion · health    │
└──────────────────────────────────────────────────────────────────────────────┘
```

Reference implementation: [`reference-implementation/registry`](../reference-implementation/registry).

## 2. Capability registration

Servers self-register a **capability manifest** (see [02-mcp-topology](02-mcp-topology.md#4-what-an-mcp-server-exposes))
through the marketplace certification pipeline. Registration:

1. Server publishes manifest (tools, schemas, side-effects, scopes, classification, cost hints).
2. **Certification pipeline** validates: schema lint, security scan, scope sanity, naming
   conventions, description quality (descriptions are embedded for discovery, so quality matters).
3. On approval, the registry indexes it: catalog row + keyword index + vector embedding.
4. The gateway picks up the new capability; it becomes discoverable to authorized callers.

Registration is **versioned and signed** — each manifest version is immutable and attributable.

## 3. Capability indexing & metadata

Each tool carries rich metadata so agents (and policy) can reason about it:

```jsonc
{
  "name": "snowflake.run_query",
  "title": "Run a read-only SQL query on Snowflake",
  "description": "Executes a SELECT against the analytics warehouse. No DML/DDL.",
  "domain": "data",
  "sideEffect": "read",
  "idempotent": true,
  "classification": "confidential",
  "scopes": ["snowflake:read:analytics"],
  "inputSchema": { /* JSON Schema */ },
  "rateLimit": "20/min/user",
  "costHint": "medium",
  "latencyP50ms": 1200,
  "owner": "team-data",
  "sla": "99.5",
  "deprecated": false,
  "examples": [ { "query": "SELECT ...", "when": "compute weekly active projects" } ],
  "embedding": "<vector>"   // of title+description+examples
}
```

## 4. Dynamic discovery flow (how an agent finds and selects a tool)

This is the heart of the framework. Agents do **progressive, just-in-time discovery**:

```
1. Agent has a task: "find recent failing CI builds for Phoenix"
2. Agent calls the Discovery tool (a meta-tool always present):
       discover_tools(intent="find recent failing CI builds for a project",
                       domain_hint="engineering")
3. Discovery service:
     a. semantic search over tool embeddings  ─┐
     b. keyword/faceted filter (domain=eng)    ├─ hybrid retrieve top candidates
     c. POLICY FILTER: drop tools this user+agent may NOT use (per gateway authZ)
     d. rank by relevance + reliability + cost
4. Returns a SHORT list (e.g. top 5) of tool schemas + usage hints — not 1000 tools
5. Agent inspects capabilities & permissions in the returned metadata
6. Agent selects cicd.list_builds(status="failed", project="PHX") and calls it
```

This keeps the agent's context lean (only relevant tool schemas enter context) **and** secure
(unauthorized tools are never even revealed). It mirrors how a human uses a search box instead of
reading the whole API catalog.

### The two-tier discovery model
- **Tier 1 — coarse catalog:** a small, always-loaded set of *domain entry-point* meta-tools
  (`discover_tools`, plus one "router" tool per domain). Cheap, always in context.
- **Tier 2 — fine tools:** the actual hundreds/thousands of tools, surfaced on demand by
  discovery. Loaded into context only when selected.

## 5. Understanding permissions before calling

Discovery returns each tool's **required scopes and a pre-authorization hint**. The gateway
exposes a `can_i_call(tool, args)` dry-run that returns `allow | deny | needs_approval` *without
executing*, so an agent can:
- choose an authorized tool over one that would be denied,
- pre-warn the user that an action will need approval,
- avoid wasting a step on a call that will be rejected.

The authoritative check still happens at execution; the dry-run is an optimization and UX aid.

## 6. Tool selection quality

To help agents pick *well*, not just *legally*:
- **Usage hints & examples** in metadata steer correct argument construction.
- **Reliability/latency/cost signals** let the agent (and orchestrator) prefer the cheaper,
  faster, more reliable tool among equivalents.
- **Deprecation steering** routes agents away from sunsetting tools toward replacements.
- **Negative examples** ("don't use this for X") reduce misuse.

## 7. Tool lifecycle management {#lifecycle}

```
 proposed ─▶ certified ─▶ active ─▶ deprecated ─▶ sunset ─▶ retired
     │           │           │          │            │
   review     security    canary →    warn          remove from
   in market   scan       full        consumers,    discovery; calls
   place       + lint     rollout     track usage    return 410-style error
```

- **Canary/rollout:** new tool versions route a slice of traffic first; auto-rollback on error
  spike or SLA breach.
- **Deprecation:** flagged in registry; discovery deprioritizes; consumers notified with sunset
  date; the registry reports *who still calls it* so owners can migrate them.
- **Retirement:** removed from discovery; lingering calls fail closed with a clear error and a
  pointer to the replacement.
- **Health-gating:** unhealthy tools (failing health checks / breached SLO) are temporarily
  hidden from discovery so agents don't select known-broken capabilities.

## 8. Why discovery is also a governance and context control

Discovery is the join point of three concerns:
- **Context engineering** — only relevant schemas enter the window (prevents explosion).
- **Security** — policy filtering means agents never see, let alone call, unauthorized tools.
- **Governance** — the registry is the single inventory for audit ("what can agents do?") and
  lifecycle control. Cross-references: [04-context-engineering](04-context-engineering.md),
  [07-permission-model](07-permission-model.md), [11-marketplace](11-marketplace.md).
