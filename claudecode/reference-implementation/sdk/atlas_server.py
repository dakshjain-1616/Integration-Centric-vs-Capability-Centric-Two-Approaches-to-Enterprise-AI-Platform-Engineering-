"""
Atlas Server SDK (docs/11 §7).

Scaffolds a compliant MCP server: declare tools with their capability metadata (side-effect,
classification, scopes, cost), get health + tracing + manifest emission for free. A team can
stand up a governed, discoverable MCP server in minutes, then `atlas publish` runs it through the
marketplace certification pipeline (docs/11 §2).

Illustrative decorator-based API; the real SDK speaks MCP over Streamable HTTP behind the gateway.
"""
from __future__ import annotations

import dataclasses
import functools
import time
from typing import Any, Callable


@dataclasses.dataclass
class ToolMeta:
    name: str
    title: str
    description: str
    side_effect: str                 # read | write | irreversible
    classification: str              # public | internal | confidential | restricted
    scopes: list[str]
    cost_hint: str = "low"
    requires_approval: bool = False
    is_external_egress: bool = False
    examples: list[str] = dataclasses.field(default_factory=list)
    handler: Callable[..., Any] | None = None


class AtlasServer:
    def __init__(self, name: str, owner: str, version: str = "0.1.0"):
        self.name = name
        self.owner = owner
        self.version = version
        self._tools: dict[str, ToolMeta] = {}

    def tool(self, *, side_effect: str, classification: str, scopes: list[str],
             title: str, description: str, cost_hint: str = "low",
             requires_approval: bool = False, is_external_egress: bool = False,
             examples: list[str] | None = None):
        """Decorator that registers a function as a governed MCP tool."""
        def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
            name = f"{self.name}.{fn.__name__}"
            self._tools[name] = ToolMeta(
                name=name, title=title, description=description, side_effect=side_effect,
                classification=classification, scopes=scopes, cost_hint=cost_hint,
                requires_approval=requires_approval, is_external_egress=is_external_egress,
                examples=examples or [], handler=fn,
            )

            @functools.wraps(fn)
            def wrapped(*a, **kw):
                start = time.monotonic()
                try:
                    return fn(*a, **kw)
                finally:
                    # Auto-tracing: every tool call is observable for free (docs/10 §9).
                    _emit_span(name, int((time.monotonic() - start) * 1000))
            return wrapped
        return deco

    # -- emitted to the Capability Registry via the certification pipeline (docs/02 §4) -----
    def manifest(self) -> dict:
        return {
            "server": self.name,
            "owner": self.owner,
            "version": self.version,
            "tools": [
                {
                    "name": t.name, "title": t.title, "description": t.description,
                    "sideEffect": t.side_effect, "classification": t.classification,
                    "scopes": t.scopes, "costHint": t.cost_hint,
                    "requiresApproval": t.requires_approval,
                    "isExternalEgress": t.is_external_egress, "examples": t.examples,
                }
                for t in self._tools.values()
            ],
        }

    def health(self) -> dict:
        return {"server": self.name, "status": "healthy", "version": self.version}


def _emit_span(tool: str, latency_ms: int) -> None:
    # Stand-in for OpenTelemetry span emission.
    pass


# --------------------------------------------------------------------------- example usage

# A team building the "phoenix-metrics" server gets governance + discovery + tracing for free.
phoenix = AtlasServer(name="phoenix_metrics", owner="team-data", version="1.2.0")


@phoenix.tool(
    side_effect="read",
    classification="confidential",
    scopes=["snowflake:read:analytics"],
    title="Project velocity metrics",
    description="Returns sprint velocity, burndown, and SLA metrics for a project from the "
                "analytics warehouse. Read-only; no DML/DDL.",
    cost_hint="medium",
    examples=["velocity and burndown for project Phoenix over the last 4 sprints"],
)
def project_velocity(project: str, sprints: int = 4) -> dict:
    # Real impl runs a parameterized read-only query; the gateway redacts PII on return.
    return {"project": project, "velocity": [23, 19, 14, 9][:sprints],
            "burndown_trend": "slipping", "sla_breaches": 3}
