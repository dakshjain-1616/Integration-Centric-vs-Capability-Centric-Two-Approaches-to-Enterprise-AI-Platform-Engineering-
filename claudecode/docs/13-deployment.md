# 13 — Deployment Architecture

> Multi-region, multi-cloud (AWS + Azure), Kubernetes-native, designed for 50,000 employees,
> thousands of tools, and millions of workflows.

## 1. Topology

```
                         ┌───────────── GLOBAL (multi-region active/active) ─────────────┐
                         │  Control plane: Registry · Policy · Identity · Marketplace ·   │
                         │  global observability lake · model routing config             │
                         │  (replicated; CRDT/consensus for config, async for analytics)  │
                         └───────┬───────────────────────┬───────────────────────┬────────┘
              ┌──────────────────▼─────┐   ┌─────────────▼────────┐   ┌──────────▼─────────────┐
              │ REGION us-east (AWS)   │   │ REGION eu-west (AWS)  │   │ REGION ap-south (Azure)│
              │ ─ Gateway fleet (HPA)  │   │ ─ Gateway fleet       │   │ ─ Gateway fleet        │
              │ ─ Agent runtime pool   │   │ ─ Agent runtime pool  │   │ ─ Agent runtime pool   │
              │ ─ Orchestrator workers │   │ ─ Orchestrator workers│   │ ─ Orchestrator workers │
              │ ─ Regional MCP servers │   │ ─ Regional MCP servers│   │ ─ Regional MCP servers │
              │ ─ Context stores (Redis│   │   (EU data resident)  │   │                        │
              │   + vector + KV)       │   │ ─ Context stores      │   │ ─ Context stores       │
              └────────────────────────┘   └───────────────────────┘   └────────────────────────┘
```

- **Control plane is global & replicated** so discovery and policy are consistent everywhere.
- **Data-touching components are regional** for latency and **data residency**
  ([02-mcp-topology §5](02-mcp-topology.md#5-topology-at-scale-regional-federation)). EU customer
  data is processed only by EU servers/runtimes; the gateway enforces residency as a policy
  attribute.
- **Multi-cloud** by design: AWS and Azure regions are peers; Kubernetes + the service mesh
  abstract the substrate. Cloud-specific MCP servers (AWS/Azure connectors) live in their cloud.

## 2. Kubernetes layout

Each region is one (or more) K8s cluster with namespaced tiers:

| Namespace | Workloads | Notes |
|---|---|---|
| `atlas-gateway` | MCP Gateway (Envoy + MCP filter), Model Gateway | HPA on RPS/latency; PodDisruptionBudgets |
| `atlas-agents` | Agent runtime pools (sandboxed) | gVisor/Firecracker RuntimeClass; tight NetworkPolicy (egress→gateways only) |
| `atlas-orchestrator` | Temporal workers, Approval service | durable; scales on workflow backlog |
| `atlas-control` | Registry, Policy (OPA), Discovery, Context Engine | stateful sets + managed DBs |
| `atlas-servers-*` | MCP servers, one namespace per domain/owner | per-team RBAC; bulkheaded |
| `atlas-observability` | OTel collectors, Prometheus, log/trace shippers | feeds central lake + SIEM |

- **Service mesh** (Istio/Linkerd) provides mTLS, SPIFFE identities, traffic policy, and
  per-service circuit breaking ([09-reliability](09-reliability.md)).
- **NetworkPolicies** enforce the zero-egress-except-gateways rule for runtimes
  ([08-security §5](08-security.md#5-data-exfiltration-controls)).

## 3. Scaling architecture (50k employees, millions of workflows)

| Layer | Scaling approach |
|---|---|
| **Gateway** | Stateless; horizontal autoscale on RPS/CPU; sharded connection pools per upstream server; tens of thousands of concurrent MCP streams per region |
| **Agent runtimes** | Stateless, disposable pods; scale-to-demand; warm pools to cut cold-start; bin-packed microVMs |
| **Orchestrator** | Temporal scales workers horizontally; workflow sharding by id; millions of in-flight durable workflows |
| **Registry/Discovery** | Read-heavy → aggressive caching + read replicas + vector index sharding; writes are rare (publishes) |
| **Policy** | OPA evaluated locally at each gateway pod (policy bundles pushed); sub-ms decisions, no central RPC on the hot path |
| **Context stores** | Redis cluster (working memory) + sharded vector DB (semantic) + KV (episodic); partitioned by tenant/region |
| **Model Gateway** | Routes to model capacity pools; queues + backpressure; prompt-cache to cut load |
| **Data** | Audit/observability to horizontally-scalable lakes (object storage + columnar); tiered retention |

**Key scaling principle:** the **hot path is local** — policy bundles, discovery cache, and OBO
minting run at the gateway pod, so per-call latency overhead stays < 50 ms even at peak and there
is no central bottleneck. The control plane handles the (much lower-rate) management traffic.

### Multi-tenancy & isolation
- **Logical tenancy** per business unit: separate namespaces, policy overlays, cost attribution,
  and data partitions; noisy-neighbor protection via quotas and bulkheads.
- **Hard isolation** option for the most sensitive units (dedicated server namespaces / clusters).

## 4. Environments & release

```
 dev ──▶ staging (prod mirror + chaos + red-team) ──▶ canary (1–5% traffic) ──▶ prod (waves)
```

- **GitOps** (Argo CD): all infra, policies, agent profiles, and server manifests are declarative
  and version-controlled; deploys are PRs with review.
- **Progressive delivery:** canary + automated rollback on SLO/error-budget breach
  ([09-reliability §9](09-reliability.md#9-slos--error-budgets)).
- **Policy & profile changes** go through the same pipeline with policy unit tests + eval gates
  ([08-security §10](08-security.md#10-security-testing)).
- **Blue/green for the gateway** to avoid dropping in-flight MCP streams (graceful drain).

## 5. Resilience posture

- **Active/active multi-region**; regional failure sheds load to peers; workflows resume from
  durable state ([09-reliability §8](09-reliability.md#8-network--regional-resilience)).
- **Backups & DR:** RPO ≈ minutes (replicated state + audit), RTO ≈ minutes-to-low-hours; DR
  drills quarterly.
- **Chaos & game-days** in staging and controlled prod exercises.

## 6. Cost & capacity management

- **FinOps integration** ([10-observability §5](10-observability.md#5-cost-observability--control)):
  per-tenant chargeback, autoscaling tuned to demand curves, spot/low-priority capacity for
  batch/eval workloads, prompt-cache and model right-sizing as primary unit-cost levers.
- **Capacity planning** off the same metrics: gateway RPS, runtime concurrency, model token
  throughput, store IOPS.

## 7. Rollout plan (phased adoption)

1. **Phase 0 — Foundation:** control plane, gateway, identity, 3–5 platform MCP servers
   (Jira, GitHub, Slack, Confluence, Snowflake), read-only agents, full audit.
2. **Phase 1 — Governed writes:** approval workflows, write tools, the canonical investigation
   workflow; one pilot business unit.
3. **Phase 2 — Marketplace & federation:** open self-service publishing; onboard business-unit
   servers; multi-agent coordination.
4. **Phase 3 — Scale-out:** multi-region/residency, 50k rollout, FinOps + SLO maturity,
   compliance certifications.

Each phase gated by the production-readiness criteria in
[14-production-readiness](14-production-readiness.md).
