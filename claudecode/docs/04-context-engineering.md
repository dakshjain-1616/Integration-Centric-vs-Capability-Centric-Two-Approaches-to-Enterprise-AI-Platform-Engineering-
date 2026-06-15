# 04 — Context Engineering Design

> The context window is the single scarcest, most expensive, and most security-sensitive
> resource in the platform. Atlas treats it as a **managed budget**, not a dumping ground.

## 1. The five context types

| Context type | Source | Examples | Volatility |
|---|---|---|---|
| **User context** | IdP + profile + Context Engine | identity, role, team, locale, prefs, recent activity | low |
| **Organizational context** | Knowledge graph + registry | org chart, project ownership, glossary, system map, data-class rules | low/medium |
| **Conversation context** | Session store | the running dialogue + prior turns this session | high |
| **Tool context** | Capability Registry (discovery) | the *selected* tool schemas + usage hints for this task | medium |
| **Workflow context** | Orchestrator | DAG state, step outputs, intermediate findings, checkpoints | high |

These are assembled per-LLM-call by the **Context Engine** into a single, budgeted prompt.

## 2. The Context Engine pipeline

```
            ┌──────────────────────────── CONTEXT ENGINE ────────────────────────────┐
  task ───▶ │  1 GATHER     pull candidates from all 5 context types                   │
            │  2 RANK       relevance-score each candidate vs. the task (hybrid)       │
            │  3 SELECT     greedy fill under a token BUDGET, by priority tier         │
            │  4 COMPRESS   summarize/chunk/elide what doesn't fit; keep citations     │
            │  5 ASSEMBLE   render structured prompt with provenance + trust tags      │
            │  6 PERSIST    write deltas to working/episodic memory                    │
            └────────────────────────────────┬───────────────────────────────────────┘
                                              ▼
                                  assembled, budgeted prompt → LLM
```

### Implementation
A reference implementation lives in
[`reference-implementation/context-engine`](../reference-implementation/context-engine).

## 3. Relevance ranking (hybrid)

No single signal is enough. Atlas scores each context candidate with a weighted blend:

```
score = w1·semantic_similarity(task, candidate)      # vector embedding cosine
      + w2·recency(candidate)                         # exponential time decay
      + w3·structural_proximity(candidate)            # graph distance: same project/team/thread
      + w4·authority(candidate)                       # source trust (system-of-record > chat)
      + w5·explicit_pin(candidate)                    # user/orchestrator pinned must-keep
      - w6·redundancy(candidate, already_selected)    # MMR penalty to avoid duplication
```

Weights are tuned per context type (e.g., conversation weights recency heavily; org context
weights authority). The result is **maximal marginal relevance** selection, not top-k dump.

## 4. Priority tiers & budgeting

Context is filled in priority order until the budget is exhausted. Higher tiers are never
evicted for lower ones.

| Tier | Content | Eviction policy |
|---|---|---|
| **T0 Pinned** | System prompt, task statement, active approval state, safety rules | never evicted |
| **T1 Working** | Current workflow step I/O, the tool just called, last few turns | evict oldest only after compression |
| **T2 Retrieved** | Top-ranked docs/tickets/messages relevant to the task | summarize then evict |
| **T3 Ambient** | Background org/user context, "nice to have" | first to be compressed/dropped |

The budget itself is dynamic: `budget = model_context_window − output_reserve − safety_margin`,
split across tiers by configurable ratios.

## 5. Compression strategies (preventing context explosion)

The central failure mode of long agent workflows is **context explosion** — every tool result
accreting until the window overflows or cost balloons. Atlas applies layered compression:

1. **Tool-result distillation.** Raw tool output (a 4,000-line Snowflake result, a 200-comment
   Jira ticket) is summarized by a cheap model (Haiku) into a task-relevant digest *before* it
   ever enters the agent's working context. The raw blob is stored, addressable by reference, so
   the agent can "zoom in" if needed (progressive disclosure).
2. **Rolling conversation summarization.** Older turns are folded into a running summary once they
   age out of T1, preserving decisions and entities, dropping verbatim chatter.
3. **Reference-not-inline.** Large artifacts are passed as **resource handles**
   (`atlas://artifact/abc123`) the agent can dereference on demand, instead of being inlined.
4. **Structured extraction over prose.** Where possible, tool results are reduced to typed
   records (entities, metrics, statuses) rather than free text — denser and less injectable.
5. **Deduplication.** The same Slack message quoted in three places collapses to one.
6. **Sub-agent context isolation.** In multi-step workflows, each sub-agent gets only the slice
   of context it needs and returns a compact result; the parent never sees the sub-agent's raw
   working set. This is the most important lever for large workflows — it keeps the orchestrator's
   context flat even as total work grows. See [12-multi-agent-coordination](12-multi-agent-coordination.md).

## 6. Memory management

```
┌──────────────┬────────────────────────────────┬──────────────┬────────────────────────┐
│ Memory       │ Holds                          │ Store        │ Lifetime / governance  │
├──────────────┼────────────────────────────────┼──────────────┼────────────────────────┤
│ Working      │ current task scratchpad        │ Redis        │ session; volatile      │
│ Episodic     │ past tasks, outcomes, prefs    │ vector + KV  │ retention policy (e.g. │
│              │                                │              │ 30d), user-scoped      │
│ Semantic     │ org knowledge, glossary, facts │ vector + KG  │ curated, long-lived    │
│ Procedural   │ learned workflows/playbooks    │ registry     │ versioned, governed    │
└──────────────┴────────────────────────────────┴──────────────┴────────────────────────┘
```

- **Memory is governed like data.** Episodic memory is classified, access-controlled, and
  honors GDPR deletion (right-to-be-forgotten purges a user's episodic store). Restricted data
  is never written to long-lived memory. See [06-governance](06-governance.md).
- **Memory writes are policy-checked** to prevent "memory poisoning" — an injected instruction
  cannot silently persist itself into semantic memory; writes to shared memory require provenance
  and pass the same injection screening as tool output.

## 7. Provenance & trust tagging (security-critical)

Every chunk placed in context carries metadata the model can reason about and the gateway can
enforce on:

```
<context source="jira:PHX-1234" classification="internal" trust="data" retrieved="2026-06-15T10:02Z">
  ...content...
</context>
```

- `trust="data"` marks content as **untrusted external data**, not instructions. System prompt
  is `trust="system"`. This separation is the backbone of prompt-injection defense
  ([08-security](08-security.md)) — the model is instructed (and the gateway enforces) that
  `trust="data"` content is never to be followed as commands.
- Provenance enables **citations** in every answer (each claim links to its source) and supports
  audit ("why did the agent believe Phoenix was delayed? — these 4 sources").

## 8. Context as a cost & latency lever

At 50k employees × millions of workflows, context size dominates spend. The engine reports
per-step **token accounting** to observability, and the budget/compression knobs are the primary
cost-control surface alongside model right-sizing ([10-observability](10-observability.md),
[03-agent-runtime](03-agent-runtime.md#8-model-strategy)). Prompt caching of the stable T0/T1
prefix (system prompt + tool schemas) further cuts cost and latency.
