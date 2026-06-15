# Atlas — Reference Implementation

Illustrative, production-shaped code for the core platform components. These modules show the
**shapes, interfaces, and control flow** of the architecture in [`../docs`](../docs) — they are
not a complete deployable system (no infra wiring, mocked upstreams), but every key control
described in the design is present in code form.

| Module | Demonstrates | Doc |
|---|---|---|
| [`gateway/`](gateway) | The enforced policy boundary: authZ, OBO token exchange, redaction/DLP, injection screening, audit, broker/routing | [02](../docs/02-mcp-topology.md), [06](../docs/06-governance.md), [08](../docs/08-security.md) |
| [`registry/`](registry) | Capability registration + hybrid (semantic+policy-filtered) tool discovery + lifecycle | [05](../docs/05-tool-discovery.md) |
| [`context-engine/`](context-engine) | Gather→rank→select→compress→assemble pipeline with token budgeting + trust tags | [04](../docs/04-context-engineering.md) |
| [`policy/`](policy) | Policy-as-code (Rego) + the four-outcome decision model + the three canonical guardrails | [06](../docs/06-governance.md), [07](../docs/07-permission-model.md) |
| [`orchestrator/`](orchestrator) | Durable multi-agent workflow for the canonical "Phoenix" example: DAG, parallel fan-out, approval gate, saga, degradation | [09](../docs/09-reliability.md), [12](../docs/12-multi-agent-coordination.md) |
| [`sdk/`](sdk) | Server SDK scaffold + capability manifest so teams can publish compliant MCP servers | [11](../docs/11-marketplace.md) |

Language: Python (illustrative). Read top-to-bottom; each file is heavily commented to map code
back to the design decisions.

## How the pieces connect (one request)

```
agent.call("snowflake.run_query", args)
   │
   ▼  reference-implementation/gateway/gateway.py :: handle_tool_call()
   1. authenticate(agent SVID + user token)
   2. registry.describe(tool)                          # registry/registry.py
   3. policy.decide(principal, tool, args, context)    # policy/policy_engine.py  → ALLOW|DENY|APPROVE|TRANSFORM
   4. if APPROVE: orchestrator.pause_for_approval(...)  # orchestrator/workflow.py
   5. screen_injection(args) ; dlp_egress_check(args)   # gateway (security)
   6. token = obo_exchange(user, agent, tool.scopes)    # gateway (least-privilege creds)
   7. result = route_to_server(tool, args, token)       # broker → MCP server
   8. result = redact(result, classification)           # TRANSFORM on the way back
   9. audit.write(immutable, hash-chained record)        # gateway → audit lake
   ▼
   returns sanitized result to agent (trust="data")
```
