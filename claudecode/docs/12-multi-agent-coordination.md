# 12 — Multi-Agent Coordination Design

> Hard problems are decomposed across **specialized agents**, each scoped to a domain (and to the
> least privilege that domain needs). A coordinator plans and delegates; specialists execute and
> return compact results. This both improves quality and **keeps context flat** as work grows.

## 1. Why multiple agents

- **Least privilege by construction** — a Sales agent simply has no GitHub access, so a Sales
  task can't reach engineering systems even if hijacked.
- **Context isolation** — each specialist works in its own context window; the coordinator only
  sees their summarized results, not their raw working sets (the key anti-explosion lever,
  [04-context-engineering §5](04-context-engineering.md#5-compression-strategies-preventing-context-explosion)).
- **Specialization** — domain-tuned prompts, tools, and examples beat one generalist.
- **Parallelism** — independent sub-tasks run concurrently, cutting wall-clock latency.

## 2. Specialized agents (examples)

| Agent | Domain access (via profile + policy) | Typical jobs |
|---|---|---|
| **Engineering Agent** | GitHub, GitLab, CI/CD, monitoring, Jira | Incident triage, build/deploy status, code/PR context |
| **Sales Agent** | Salesforce, HubSpot, revenue/analytics | Pipeline, account health, deal desk |
| **Operations Agent** | Jira, Linear, Asana, Confluence/Notion, reporting | Project status, reporting, coordination |
| **Data Agent** | Snowflake, BigQuery, Postgres (read) | Metrics, queries, dashboards |
| **Comms Agent** | Slack, Teams, Email | Drafting, notifying, summarizing threads |
| **Coordinator** | No system tools; only delegation + orchestration | Plan, route, synthesize, manage approvals |

Each is a marketplace artifact ([11-marketplace](11-marketplace.md)) with its own scoped profile
([03-agent-runtime §3](03-agent-runtime.md#3-agent-profiles)).

## 3. Coordination patterns

| Pattern | When | How |
|---|---|---|
| **Orchestrator–worker** (default) | Most multi-system tasks | Coordinator decomposes into a DAG, delegates sub-tasks to specialists, synthesizes results |
| **Pipeline** | Staged transformation | Output of one specialist feeds the next (e.g., gather → analyze → draft) |
| **Parallel fan-out / gather** | Independent sub-tasks | Specialists run concurrently; coordinator joins (with a barrier only when it needs all results) |
| **Blackboard** | Loosely-coupled contributions | Specialists post structured findings to a shared, governed workspace; coordinator reads |
| **Negotiation / escalation** | Conflicts or ambiguity | Specialist escalates to coordinator or human when blocked or low-confidence |

## 4. The agent-to-agent (A2A) bus

Agents don't call each other's internals; they communicate through a **governed coordination bus**
mediated by the platform:

- **Task delegation messages** are typed contracts: `{goal, inputs, constraints, budget, deadline,
  expectedOutputSchema}`. A specialist returns `{status, result, citations, confidence, cost}`.
- **Mediated, not peer-to-peer:** the coordinator delegates *through the orchestrator*, so every
  delegation is policy-checked, budgeted, traced, and audited — a specialist can't be coerced into
  acting outside its own grants, and inter-agent messages are `trust="data"` (an agent can't inject
  instructions into another agent any more than a tool can).
- **Shared workspace** (blackboard) entries are classified and access-controlled like any data;
  writes are provenance-tagged to prevent cross-agent memory poisoning.
- **Budgets cascade:** the coordinator's budget is split across delegations; no sub-agent can
  exceed its slice ([03-agent-runtime §2](03-agent-runtime.md#2-the-reasonact-loop)).

## 5. Worked example — the canonical workflow {#worked-example}

> *"Investigate why Project Phoenix is delayed and create an executive update."*

```
USER (Slack) ──▶ COORDINATOR AGENT
  │  plans a DAG, delegates to specialists (parallel where independent), under one workflow id
  │  (durable in the Orchestrator; every step traced & audited)
  ▼
  ├─[parallel]─▶ OPS AGENT      : jira.search_issues(project=PHX, status changes, blockers)
  │                              meeting-notes (Confluence/Notion) review
  ├─[parallel]─▶ ENG AGENT      : github.activity(PHX repos): PR velocity, stuck PRs, incidents
  │                              cicd.list_builds(status=failed)  + monitoring signals
  ├─[parallel]─▶ DATA AGENT     : snowflake.run_query(project velocity, burndown, SLA metrics)
  └─[parallel]─▶ COMMS AGENT    : slack.search(#phoenix): risks/escalations/sentiment
        │
        ▼  each returns a COMPACT, CITED finding (not raw dumps) → coordinator context stays small
  COORDINATOR : synthesize findings → root-cause narrative + evidence
        │       (LLM reasons over ~6 distilled findings, each with provenance)
        ▼
  COORDINATOR : draft executive summary (structured: status, root causes, impact, recommendation)
        │
        ▼
  GOVERNANCE  : posting to #exec-staff & emailing VP = external-ish comms →
        │       policy may require human (project lead) approval of the draft  [APPROVE gate]
        ▼  (workflow pauses durably; lead approves in Slack)
  COMMS AGENT : slack.post_message(#exec-staff, summary)  +  email.send(stakeholders)
        │       idempotency keys; saga compensation if a send fails
        ▼
  DONE        : every step attributable; summary carries citations to Jira/GitHub/Slack/metrics
```

Why this is robust:
- **Context stays flat** — the coordinator never ingests 200 Jira comments or a 4k-row query;
  it sees five distilled, cited findings. Sub-agent isolation is what prevents context explosion.
- **Least privilege** — the Data agent can't post to Slack; the Comms agent can't query Snowflake.
  The blast radius of any one specialist is its domain only.
- **Resilient** — if the Data agent's warehouse is down, the coordinator proceeds with a noted gap
  ([09-reliability §5](09-reliability.md#5-graceful-degradation)) rather than failing the whole task.
- **Governed** — the outbound exec comms hit an approval gate; nothing is sent on the org's behalf
  without the human sign-off policy requires.
- **Auditable** — one `workflowId` ties every sub-agent action, source, and decision together
  ([10-observability §2](10-observability.md#2-distributed-tracing-across-the-agent-path)).

This reusable workflow is itself a marketplace artifact ("investigate-delayed-project") other
teams can adopt and parameterize.

## 6. Conflict resolution & quality

- **Confidence-weighted synthesis:** specialists return confidence; the coordinator weighs and,
  on disagreement, can request a second specialist or escalate to a human.
- **Adversarial check (high-stakes):** for important conclusions, a separate "critic" agent
  reviews the synthesis for unsupported claims before it's surfaced — uncited assertions are
  flagged or dropped.
- **Deadlock/loop guards:** the orchestrator enforces budgets and detects delegation cycles,
  breaking them and escalating rather than spinning.

## 7. When NOT to use multiple agents

Single-agent is preferred for simple, single-domain tasks (lower latency, less overhead). The
coordinator decides based on task complexity, number of domains touched, and parallelizable
structure — multi-agent is an optimization for breadth and isolation, not a default for everything.
