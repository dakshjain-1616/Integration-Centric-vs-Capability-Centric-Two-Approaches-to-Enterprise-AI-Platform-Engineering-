# 10 — Observability Architecture

> Every tool call, workflow, approval, and security decision is an observable event. Atlas
> instruments the **whole agent→gateway→tool path** with OpenTelemetry so you can answer "what
> did this agent do, why, how much did it cost, and was it safe?"

## 1. The four observability pillars (+ AI-specific signals)

| Pillar | What | Backend |
|---|---|---|
| **Traces** | End-to-end span tree: task → plan → each tool call → upstream system | OpenTelemetry → Tempo/Jaeger |
| **Metrics** | Rates, latencies, success/error, cost, budget burn | Prometheus → Grafana |
| **Logs** | Structured app + decision logs | Loki / OpenSearch |
| **Audit** | Immutable governance events ([06](06-governance.md#7-audit-logging)) | WORM lake + SIEM |
| **AI signals** | Tokens, model, cache-hit, tool-selection quality, hallucination/grounding flags, approval rates | Prometheus + eval store |

## 2. Distributed tracing across the agent path

A single `traceId` follows a task from the Slack message through the runtime, the gateway,
policy evaluation, the OBO exchange, the MCP server, and back:

```
trace 0af7…  task: "investigate Phoenix delay"
└─ span agent.plan (Opus)                        1.8s  tokens=12k
   ├─ span discover_tools                         120ms
   ├─ span tool.jira.search_issues               640ms  ── span gateway.authz  8ms (ALLOW)
   │                                                     └─ span obo.exchange  6ms
   ├─ span tool.github.list_commits              510ms
   ├─ span tool.slack.search (DEGRADED→retry)    2.1s   ── breaker half-open
   ├─ span tool.snowflake.run_query              1.2s   ── span gateway.dlp  redacted=PII
   ├─ span agent.synthesize (Sonnet)             0.9s   tokens=8k
   └─ span tool.slack.post_message (APPROVED)    300ms  ── span approval.wait  42s (u/lead)
```

Every span carries: actor (user+agent), workflow id, policy decision, classification, tokens,
cost, and result status — so a trace *is* the audit story, visualized.

## 3. Metrics catalog

**Tool/usage:** calls/sec by tool & domain, success rate, P50/P95/P99 latency, error breakdown,
circuit-breaker state, discovery hit-rate.
**Workflow:** completion rate, partial-failure rate, mean steps/workflow, mean duration, retries,
compensation events.
**Cost:** tokens & USD per task / per user / per team / per tool; cache-hit ratio; model mix
(Opus/Sonnet/Haiku split); cost-per-successful-outcome.
**Security:** denies, approvals (requested/granted/expired), injection-screen hits, DLP redactions,
break-glass uses, anomaly alerts.
**Reliability:** SLO burn, server health, breaker trips, queue depth, region failovers.

## 4. Dashboards by audience

| Audience | Dashboard | Answers |
|---|---|---|
| **Engineering / Platform** | Service health, SLO burn, latency heatmaps, breaker states, error budgets, top failing tools | "Is the platform healthy? What's breaking?" |
| **Security / SOC** | Denies, approvals, injection/DLP hits, anomaly feed, break-glass log | "Is anything abusive happening?" |
| **FinOps** | Cost by team/tool/user, model mix, cache savings, cost trend | "Where is spend going? Where to optimize?" |
| **Executive** | Adoption (active users, workflows/day), success rate, time-saved estimate, top use cases, ROI | "Is this delivering value safely?" |
| **Business-unit owners** | Their agents/tools usage, success, cost, incidents | "How are my team's agents doing?" |

## 5. Cost observability & control

At 50k employees × millions of workflows, cost is a first-class signal:
- **Per-everything attribution** (user/team/agent/tool/workflow) from the same spans.
- **Budgets & alerts:** teams get cost budgets; the Model Gateway enforces hard caps and the
  Context Engine's token accounting feeds anomaly detection (a workflow burning 10× normal tokens
  alerts before it runs away).
- **Optimization levers surfaced:** cache-hit ratio, model right-sizing opportunities, context
  bloat hot-spots ([04-context-engineering §8](04-context-engineering.md#8-context-as-a-cost--latency-lever)).
- **Showback/chargeback** reports so business units see (and own) their consumption.

## 6. AI-quality observability

Beyond ops metrics, Atlas tracks whether agents are *good*:
- **Grounding/citation rate** — fraction of claims backed by a cited source; uncited claims flag.
- **Tool-selection quality** — did the agent pick an appropriate, authorized tool? (sampled evals)
- **Task success / user feedback** — thumbs, edits, re-asks; outcome labels.
- **Offline eval harness** — golden tasks replayed on each agent-profile/model change to catch
  regressions before rollout (ties to marketplace certification, [11-marketplace](11-marketplace.md)).
- **Drift detection** — shifts in success/cost/latency distributions over time.

## 7. Security events → SIEM & detection

The audit stream is mirrored in real time to the **SIEM**, where detection rules and anomaly
models run:
- rule examples: spike in denies for one agent; `Restricted` access outside business hours;
  external egress shortly after bulk `Confidential` read; repeated approval-bypass attempts.
- alerts route to the SOC with the full trace attached for one-click forensics.

## 8. Audit reports & evidence

- **Scheduled compliance reports** (SOC2 access reviews, GDPR data-access logs) generated from
  the audit lake.
- **On-demand evidence packs** for an auditor or incident: "everything agent X did for user Y
  between dates," fully attributable and tamper-evident.
- **Lineage views:** for any output (an exec summary), trace every source and tool that produced
  it — essential for trust and dispute resolution.

## 9. Instrumentation standard

- **OpenTelemetry** semantic conventions everywhere; the **gateway auto-instruments** every MCP
  call so server teams get tracing "for free."
- **Correlation:** `traceId` ↔ `workflowId` ↔ `auditId` ↔ `userId/agentId` join across all
  backends, so any view can pivot to any other.
- **Retention tiers:** hot (real-time, days) → warm (weeks) → cold/WORM audit (years, per
  compliance).
