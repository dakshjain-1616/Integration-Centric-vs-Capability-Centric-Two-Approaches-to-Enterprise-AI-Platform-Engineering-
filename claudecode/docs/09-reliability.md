# 09 — Reliability & Fault Tolerance

> Agent workflows are long-running, span many third-party systems, and are non-deterministic.
> Reliability comes from **durable orchestration**, **graceful degradation**, and **never losing
> the audit/state of partial work**.

## 1. Failure domains

| Failure | Example | Strategy |
|---|---|---|
| **Unavailable MCP server** | Jira server down | Health-gate + circuit breaker + degrade |
| **Failed tool call** | Transient 500 / timeout | Retry with backoff + idempotency |
| **Partial workflow failure** | Step 5 of 8 fails | Saga compensation + checkpoint/resume |
| **Network outage** | Region link flaps | Regional failover + retries + queueing |
| **Stale context** | Cached data outdated | TTL + revalidation + freshness tags |
| **Model/LLM failure** | Provider error / rate limit | Model Gateway fallback + retry |
| **Runtime crash** | Agent pod dies mid-task | Durable execution replays from checkpoint |

## 2. Durable orchestration (the core mechanism)

Multi-step workflows run on a **durable execution engine (Temporal)**. Each step is a recorded,
**checkpointed** activity with exactly-once semantics. If anything crashes — runtime, gateway,
even the engine worker — the workflow **resumes from the last completed step**, not from scratch.

```
 Workflow: Phoenix investigation
   [✓ search Jira] [✓ read GitHub] [✓ analyze Slack] [✗ query metrics] ...
                                                          │ crash here
                                                          ▼
   on restart: replay history → resume at "query metrics" (steps 1–3 NOT re-run)
```

This is what makes human approvals (which may take days) and long investigations safe: the
workflow's state is durable and resumable. See
[`reference-implementation/orchestrator`](../reference-implementation/orchestrator).

## 3. Retries & idempotency

- **Classify failures:** retryable (timeout, 429, 503) vs. terminal (400, 403, validation).
- **Exponential backoff with jitter** on retryable failures, capped attempts.
- **Idempotency keys:** every `write` tool call carries an idempotency key so a retried call
  doesn't double-post a Slack message or create two Jira tickets. The gateway and well-behaved
  servers honor it; for servers that can't, the gateway dedupes by key + args hash.
- **Read tools** are assumed idempotent and retried freely; **irreversible** tools are *never*
  blindly retried — they require confirmation of prior outcome first.

## 4. Circuit breakers & health gating

- Per-(server,tool) **circuit breakers**: after N consecutive failures, the breaker opens and the
  tool is temporarily removed from discovery ([05-tool-discovery §7](05-tool-discovery.md#lifecycle)),
  so agents stop selecting a known-broken capability.
- **Health checks** on every server; unhealthy upstreams are evicted from the gateway's pool.
- **Bulkheads:** per-server connection pools and concurrency limits so one slow system (e.g.,
  Snowflake under load) can't exhaust resources and starve others.

## 5. Graceful degradation

A workflow should produce the **best partial answer** when something is unavailable rather than
failing wholesale:

- **Optional vs. required steps:** the orchestrator marks steps as required or best-effort. If
  Slack analysis fails but Jira/GitHub/metrics succeed, the exec summary is produced **with a
  noted gap** ("Slack discussion unavailable") rather than aborting.
- **Fallback sources:** if the primary metrics warehouse (Snowflake) is down, fall back to a
  cached/secondary source with a freshness caveat.
- **Confidence & caveats surfaced to the user:** degraded results are labeled, never silently
  presented as complete.

## 6. Saga / compensation for writes

For workflows that mutate multiple systems, Atlas uses the **saga pattern**: each write step has a
**compensating action**. If a later step fails irrecoverably, completed writes are compensated
(or flagged for human cleanup if compensation isn't possible).

```
create Jira ticket  ──compensate──▶ close/delete ticket
post Slack update   ──compensate──▶ post correction / delete
(irreversible step) ──no auto-compensate──▶ require human approval BEFORE, not rollback AFTER
```

Irreversible actions are pushed as late as possible in the DAG and gated by approval, so
compensation is rarely needed for the unrecoverable kind.

## 7. Stale context handling

- Cached context carries a **freshness tag + TTL**; the Context Engine revalidates (or refetches)
  when staleness would affect a decision.
- **Write-after-read hazards:** before an action depending on a read (e.g., "transition the
  ticket if still Open"), the agent re-reads or uses an optimistic-concurrency check so it doesn't
  act on outdated state.
- Long-paused workflows (awaiting approval) **re-validate critical preconditions on resume**.

## 8. Network & regional resilience

- **Active/active multi-region** control plane; gateways and runtimes are regional with
  cross-region failover ([13-deployment](13-deployment.md)).
- **Queued, at-least-once delivery** for asynchronous steps (notifications, exports) via a durable
  queue, so a network blip delays rather than drops them.
- **Graceful drain** on deploys/outages: in-flight workflows checkpoint and migrate.

## 9. SLOs & error budgets

| Service | SLO (target) |
|---|---|
| MCP Gateway availability | 99.95% |
| Tool-call success (excl. upstream outages) | 99.9% |
| Workflow completion (no data loss / always resumable) | 99.99% |
| P95 single tool-call latency overhead (gateway) | < 50 ms |

Error budgets gate releases; SLO burn alerts page the platform team
([10-observability](10-observability.md)). Reliability is continuously verified with **chaos
testing** (kill servers, inject latency, drop a region) in staging and game-days in production.

## 10. Data durability

- Audit log: append-only, replicated, WORM-mirrored — never lost.
- Workflow state: Temporal's replicated event history.
- Context/memory: replicated stores with backups; loss of volatile working memory degrades to
  re-derivation, never to a corrupted or unauditable state.
