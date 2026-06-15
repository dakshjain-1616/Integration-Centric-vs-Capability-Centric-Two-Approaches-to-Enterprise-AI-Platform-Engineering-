# Enterprise MCP Ecosystem

A two-part body of work on building a **production-grade, Model Context Protocol (MCP)–powered AI
platform** for a large enterprise — one part a working reference implementation, the other a
principal-level architecture design.

## Repository layout

| Path | What it is |
|---|---|
| [`neo-mcp/`](neo-mcp) | **Working implementation** — a runnable enterprise MCP platform in Python (FastAPI gateway, policy engine, context engine, orchestrator, multi-agent coordination, observability, marketplace) with 141 tests and an end-to-end demo. |
| [`claudecode/`](claudecode) | **Architecture design — "Atlas"** — a 14-deliverable platform architecture (docs + illustrative reference code) of the kind a Principal AI Platform Engineer would propose for a Fortune 500 deployment. |
| [`blog_post.md`](blog_post.md) | Narrative write-up of the work. |

The two folders are complementary: `claudecode/` is the **design and decision record**; `neo-mcp/`
is a **concrete implementation** of the same ideas. Both center on the same principles — MCP as the
universal contract, the gateway as the enforced policy boundary, least-privilege access, treating
tool output as untrusted data, and end-to-end auditability.

## Quick start

**Run the implemented platform** ([`neo-mcp/`](neo-mcp)):
```bash
cd neo-mcp
python -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
python scripts/demo.py        # end-to-end demo across every layer
pytest                        # 141 tests
```

**Read the architecture** ([`claudecode/`](claudecode)):
- Start at [`claudecode/README.md`](claudecode/README.md) for the master diagram and the index of
  all 14 deliverables.
- Run its illustrative reference code: `cd claudecode/reference-implementation && python3 demo.py`.

## Topics covered

MCP server/client topology · dynamic tool discovery · context engineering & compression ·
multi-system workflow orchestration · agent governance & human-in-the-loop approvals ·
RBAC/ABAC permission model · security (prompt injection, exfiltration, privilege escalation) ·
reliability & fault tolerance · observability & cost · agent marketplace · multi-agent
coordination · multi-region deployment · production readiness.

## Status

Research / portfolio work. The implementation uses mocked upstream systems; the architecture is a
design proposal. See each folder's README and `production_readiness` docs for the honest "what's
ready vs. what's next" assessment.
