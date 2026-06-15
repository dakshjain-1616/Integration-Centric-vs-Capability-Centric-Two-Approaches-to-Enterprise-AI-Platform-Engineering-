# Neo MCP — Enterprise MCP-Powered AI Platform

A runnable, production-shaped implementation of an enterprise platform that lets AI agents securely
**discover, access, and orchestrate** capabilities across enterprise systems through the
**Model Context Protocol (MCP)**. Every tool call is authenticated, authorized, inspected, logged,
and observable.

> Part of the [Enterprise MCP Ecosystem](../README.md). For the broader architecture design, see
> the sibling [`claudecode/`](../claudecode) ("Atlas") folder.

## Core principles

- **Security first** — every tool call is authenticated, authorized, screened, and audited.
- **Governance by default** — a policy engine enforces allow / deny / approval on all operations.
- **Observable everywhere** — metrics, tracing, audit logs, and cost tracking on every operation.
- **Resilient by design** — circuit breakers, retries, fallbacks, and health checks at every layer.

## What's inside

```
src/neo_mcp/
├── gateway/        MCP gateway: registry, auth, router, server
├── context/        Context engineering: manager, compressor, prioritizer, memory
├── governance/     Policy engine, policies, human approval workflows
├── permissions/    RBAC/ABAC permission model + manager
├── security/       Injection detection, sanitizer, exfiltration protection
├── reliability/    Circuit breaker, retry, fallback, health checks
├── observability/  Metrics, tracer, audit log, cost tracker, dashboards
├── orchestrator/   Workflow engine + multi-step workflows
├── multiagent/     Coordinator, delegation, specialized agents
├── marketplace/    Publishing, registry, models
├── servers/        Example MCP servers (Jira, GitHub, Slack, Confluence, Salesforce, Postgres)
├── agent/          Agent runtime, session, LLM client
├── api/            FastAPI management API (servers, policies, marketplace, workflows, audit)
└── cli/            Admin CLI
```

Maps directly to the 14 platform concerns documented in [`docs/architecture.md`](docs/architecture.md)
and assessed in [`docs/production_readiness.md`](docs/production_readiness.md).

## Requirements

- Python ≥ 3.11

## Setup

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -e ".[dev]"
```

## Run

**End-to-end demo** — exercises every layer (gateway, auth, policy, marketplace, orchestrator,
multi-agent, security detection, observability):
```bash
python scripts/demo.py
```

**Management API** (FastAPI, served at `http://localhost:8000`, docs at `/docs`):
```bash
uvicorn "neo_mcp.api.main:create_platform_api" --factory --reload
```

**Admin CLI** (talks to the running API):
```bash
python -m neo_mcp.cli.main health-check
python -m neo_mcp.cli.main --help
```

## Tests

```bash
pytest                 # 141 tests
pytest --cov=neo_mcp   # with coverage
```

## Notes & scope

- Upstream systems (Jira, GitHub, Slack, etc.) are **mocked** — this demonstrates the platform's
  control, governance, and orchestration layers, not live integrations.
- No real credentials are required or stored; see [`docs/production_readiness.md`](docs/production_readiness.md)
  for the gap analysis toward a real deployment.

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — full architecture (14 sections, diagrams).
- [`docs/production_readiness.md`](docs/production_readiness.md) — readiness assessment.
- [`plans/plan.md`](plans/plan.md) — build plan.
