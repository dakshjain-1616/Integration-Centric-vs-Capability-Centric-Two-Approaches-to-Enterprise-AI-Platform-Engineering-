# 03 — Agent Runtime Architecture

## 1. What the runtime is

The Agent Runtime is the sandboxed execution environment for a single agent session. It runs the
**reason→act loop**, holds the agent's working context, and acts as an **MCP client** to the
gateway. It is stateless across sessions (all durable state lives in the Context Engine and
Orchestrator), so it scales horizontally and is disposable.

```
┌──────────────────────── AGENT RUNTIME (one per session, sandboxed) ────────────────────────┐
│                                                                                             │
│   ┌─────────────┐    ┌──────────────────┐    ┌────────────────┐    ┌─────────────────────┐  │
│   │  Session     │   │   Reason/Act      │   │  MCP Client     │   │  Context Assembler  │  │
│   │  Controller  │──▶│   Loop (LLM)      │──▶│  (to Gateway)   │──▶│  (calls Context Eng)│  │
│   │  (lifecycle, │   │  plan→call→observe│   │  tools/list,    │   │  budget, compress,  │  │
│   │   budgets)   │◀──│  ←─ loop          │◀──│  tools/call     │◀──│  rank, memory       │  │
│   └─────────────┘    └──────────────────┘    └────────────────┘    └─────────────────────┘  │
│          │                     │                      │                       │              │
│          └──────── Guardrails (input/output) · Cost meter · Tracer (OTel) ────┘              │
│                                                                                             │
│   Sandbox: gVisor/Firecracker · no egress except Gateway+Model Gateway · ephemeral FS       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. The reason/act loop

The loop is the classic agentic pattern, hardened for enterprise:

```
1. Receive task + assembled context (from Context Engine)
2. LLM proposes next step: a tool call, a sub-task delegation, an answer, or an approval request
3. Pre-flight: guardrails + policy pre-check (gateway will re-check authoritatively)
4. Execute via MCP client → Gateway → tool
5. Observe result → treat as UNTRUSTED data (wrapped, never executed as instructions)
6. Context Engine folds result into working context (compress/rank/budget)
7. Repeat until: task done · budget exhausted · approval pending · error/abort
```

Loop controls (set per agent profile / per task):
- **Step budget** (max tool calls), **token budget**, **wallclock budget**, **cost budget**.
- **Loop/oscillation detection** — if the agent repeats the same failing call, it breaks and
  escalates rather than burning budget.
- **Stop conditions** are explicit and enforced by the Session Controller, not left to the LLM.

## 3. Agent profiles

An **Agent Profile** is the declarative identity of an agent — its capabilities, limits, and
governance. Profiles are versioned artifacts in the marketplace.

```yaml
# agent-profile: engineering-incident-agent
apiVersion: atlas/v1
kind: AgentProfile
metadata:
  name: engineering-incident-agent
  owner: team-sre
  version: 2.1.0
spec:
  model:
    primary: claude-opus-4-8          # default to latest, most capable Claude
    fallback: claude-sonnet-4-6
  systemPrompt: prompts/eng-incident.md
  allowedServers: [github, cicd, monitoring, jira, slack]
  deniedTools: ["github.delete_repo", "cicd.deploy_production"]   # belt-and-suspenders
  budgets:
    maxSteps: 40
    maxTokens: 300000
    maxCostUSD: 5.00
    wallclockSeconds: 600
  autonomy: supervised               # autonomous | supervised | read-only
  humanApproval:
    required: ["*.write", "*.irreversible"]   # categories needing human sign-off
  memory:
    episodic: true
    retentionDays: 30
  dataClassMax: confidential          # may not touch "restricted"
```

The profile is enforced in **two places**: advisory inside the runtime (fast feedback) and
**authoritatively at the gateway** (the runtime cannot widen its own grants).

## 4. Autonomy levels

| Level | Behavior |
|---|---|
| **read-only** | May call only `read`/idempotent tools. Cannot mutate anything. |
| **supervised** | May propose writes; each write/irreversible action requires human approval per policy. |
| **autonomous** | May execute pre-approved write categories within budget; irreversible still gated. |

Autonomy is per-profile and can be further tightened per-task or per-data-class by policy.

## 5. Sandboxing & isolation

- Each session runs in a **microVM / gVisor sandbox** with an ephemeral filesystem.
- **Egress is locked down** to exactly two destinations: the MCP Gateway and the Model Gateway.
  No agent can reach the public internet or internal systems directly.
- Secrets are never injected into the runtime; the gateway holds and uses them on the agent's
  behalf (the runtime only ever holds short-lived, scoped session tokens).
- Generated code execution (if a profile allows it) runs in a **second, nested sandbox** with no
  network and a tmpfs, results returned as data.

## 6. State & durability

The runtime is deliberately near-stateless:

| State | Where it lives | Why |
|---|---|---|
| Conversation/working context | Context Engine (Redis + vector store) | survives runtime restarts; enables compression |
| Long-term memory | Context Engine (episodic/semantic stores) | cross-session continuity |
| Workflow progress | Orchestrator (Temporal) | durable, resumable, exactly-once steps |
| Audit trail | Observability/Audit store | tamper-evident, immutable |

If a runtime pod dies mid-task, the **Orchestrator** restarts it and replays from the last
checkpoint; the Context Engine rehydrates working context. See [09-reliability](09-reliability.md).

## 7. Single-agent vs. orchestrated

- For simple Q&A ("what's the status of PHX-1234?"), a single runtime handles the whole loop.
- For multi-system workflows ("investigate why Phoenix is delayed…"), the runtime hands off to
  the **Orchestrator**, which decomposes the task into a DAG and may spin up multiple specialized
  agent runtimes that coordinate. See [12-multi-agent-coordination](12-multi-agent-coordination.md).

## 8. Model strategy

- Atlas is model-agnostic but defaults to the **latest Claude models**: Opus 4.8 for hard
  planning/reasoning, Sonnet for routine tool-use loops, Haiku for cheap classification/routing
  and context compression.
- The **Model Gateway** does dynamic routing (right-size the model per step), prompt caching,
  and enforces cost budgets. A planner step might use Opus; the 30 follow-on tool-use turns use
  Sonnet; summarization uses Haiku. This is a major cost lever at 50k-employee scale.
