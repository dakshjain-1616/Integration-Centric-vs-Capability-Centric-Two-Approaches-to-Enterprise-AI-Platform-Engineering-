# 11 — Agent Marketplace

> A self-service catalog where any team can **publish** tools, MCP servers, workflows, and
> reusable agents — and any team can **discover** and adopt them — all under a certification and
> governance pipeline. This is how Atlas scales across business units without central bottleneck.

## 1. Publishable artifact types

| Artifact | What it is | Example |
|---|---|---|
| **MCP Server** | An adapter exposing a system's capabilities | "Procurement MCP server" |
| **Tool** | A single capability within a server | `procurement.create_po` |
| **Workflow** | A reusable, parameterized multi-step orchestration | "Quarterly access review" |
| **Agent** | A packaged agent profile (prompt + tools + budgets + policy) | "Sales-deal-desk agent" |
| **Prompt / Playbook** | Curated prompt templates / procedures | "Incident comms template" |

All are **versioned, signed, owned, and governed** the same way.

## 2. The publish → certify → list pipeline

```
 author ──submit──▶ [ AUTOMATED CERTIFICATION ] ──▶ [ HUMAN REVIEW ] ──▶ [ LIST ] ──▶ adopt
                       │ schema lint               │ security sign-off    │ in registry
                       │ security scan (SAST/deps) │ scope minimization   │ discoverable
                       │ scope/permission analysis │ data-class assign    │ to authorized
                       │ injection scan of descs   │ owner attestation    │ consumers
                       │ eval harness (quality)    │ compliance check     │
                       │ policy unit tests         │                      │
                       ▼                           ▼                      ▼
                    fail → return to author     fail → feedback        usage analytics
```

- **Automated gates** (CI): manifest/schema validity, dependency & secret scanning, scope
  analysis (reject over-broad scopes), description injection-screening, quality evals against
  golden tasks, and policy tests.
- **Human gates:** security review, data-classification assignment, and owner attestation for
  anything touching `Confidential`/`Restricted` data. Risk-tiered — a `Public` read-only tool can
  be largely auto-certified; a `finance.approve_*` tool gets full human review + dual sign-off.

## 3. Discovery in the marketplace

Two complementary surfaces:
- **Human portal** — a web catalog: browse/search by domain, read docs, see ratings, usage,
  reliability, cost, owner, and "used by N teams." Teams shop here to adopt capabilities.
- **Agent discovery** — the same registry powers runtime tool discovery
  ([05-tool-discovery](05-tool-discovery.md)); marketplace metadata (ratings, reliability) feeds
  the agent's ranking so popular, reliable tools surface first.

Quality signals: ⭐ ratings, adoption count, success rate, P95 latency, cost hint, freshness,
deprecation status, owner responsiveness SLA.

## 4. Versioning & compatibility

- **Semver** for every artifact; immutable, signed releases.
- **Consumers pin** a version or track a channel (`stable`, `beta`, `canary`).
- **Breaking changes** require a major bump and a migration note; the registry warns dependent
  consumers and tracks who must migrate.
- **Canary rollout & auto-rollback** for new versions ([05-tool-discovery §7](05-tool-discovery.md#lifecycle)).
- **Deprecation lifecycle** with sunset dates and usage tracking so nothing breaks silently.

## 5. Governance of the marketplace itself

- **Ownership is mandatory** — every artifact has an accountable owning team and on-call contact;
  ownerless artifacts are auto-deprecated.
- **Re-certification on change** — any manifest/behavior change re-enters the pipeline; signed
  manifests make silent changes ("rug pulls") detectable ([08-security §4](08-security.md#4-tool-injection--supply-chain-integrity)).
- **Tiered trust** — platform / business-unit / third-party tiers get proportionate scrutiny and
  sandbox isolation ([02-mcp-topology §2](02-mcp-topology.md#2-mcp-server-taxonomy)).
- **Policy attached at publish** — default policies and required scopes are declared with the
  artifact and reviewed; consumers can only further restrict, never widen.
- **Periodic review** — scheduled re-attestation of high-risk artifacts (SOC2 alignment).

## 6. Reuse & network effects

The marketplace turns one team's integration into everyone's building block:
- A "Phoenix metrics" server built by the data team becomes instantly usable by ops, eng, and
  exec agents.
- Reusable **workflows** ("investigate a delayed project") are parameterized and shared, so the
  canonical example workflow becomes a one-click capability other teams adopt.
- **Composition:** published agents/workflows can be composed into bigger ones, with dependency
  tracking so a change to a base tool flags downstream consumers.

## 7. Developer experience

- **Server SDK & templates** ([`reference-implementation/sdk`](../reference-implementation/sdk))
  scaffold a compliant MCP server (manifest, scopes, health, tracing) in minutes.
- **Local sandbox** to test a server against a mock gateway with policy simulation before
  submitting.
- **`atlas` CLI:** `atlas init server`, `atlas validate`, `atlas publish`, `atlas eval`,
  `atlas deprecate`.
- **Self-service with guardrails:** teams move fast (publish their own capabilities) while the
  pipeline guarantees platform-wide safety and consistency.

The marketplace is the organizational scaling mechanism: **central platform owns the rails and the
gates; business units own the capabilities** — which is the only way to cover thousands of tools
without a central team becoming the bottleneck.
