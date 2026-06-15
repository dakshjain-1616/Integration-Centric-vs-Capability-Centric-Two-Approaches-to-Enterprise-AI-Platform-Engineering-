"""
Atlas Capability Registry + Discovery (docs/05).

System of record for every MCP server/tool, and the engine behind dynamic, just-in-time tool
discovery. Discovery is a *retrieval* problem (hybrid semantic + keyword) with a *policy filter*
applied at the gateway — you never dump thousands of tool schemas into an agent's context.

Illustrative: in-memory catalog + a pluggable embedder. In production: Postgres (catalog) +
OpenSearch (keyword) + a vector DB (semantic), with signed, versioned manifests.
"""
from __future__ import annotations

import dataclasses
import math
from typing import Callable, Optional


@dataclasses.dataclass(frozen=True)
class ToolSpec:
    name: str
    server: str
    domain: str
    title: str
    description: str
    side_effect: str                  # read | write | irreversible
    classification: str               # public | internal | confidential | restricted
    required_scopes: frozenset[str]
    requires_approval: bool = False
    is_external_egress: bool = False  # does this tool send data outside the org?
    cost_hint: str = "low"            # low | medium | high
    reliability: float = 0.99         # rolling success rate (feeds ranking)
    deprecated: bool = False
    version: str = "1.0.0"
    examples: tuple[str, ...] = ()
    _embedding: tuple[float, ...] = ()  # of title+description+examples


# Embedder is injected so this file stays dependency-free; real impl calls an embedding model.
Embedder = Callable[[str], tuple[float, ...]]


class CapabilityRegistry:
    def __init__(self, embedder: Embedder):
        self._tools: dict[str, ToolSpec] = {}
        self._embed = embedder
        self._health: dict[str, bool] = {}            # server -> healthy?
        self._breaker_open: set[str] = set()          # tools temporarily hidden (docs/09 §4)

    # -- registration: via the marketplace certification pipeline (docs/11) -----------------
    def register(self, tool: ToolSpec) -> None:
        text = f"{tool.title}\n{tool.description}\n" + "\n".join(tool.examples)
        self._tools[tool.name] = dataclasses.replace(tool, _embedding=self._embed(text))
        self._health.setdefault(tool.server, True)

    def deprecate(self, tool_name: str) -> None:
        t = self._tools.get(tool_name)
        if t:
            self._tools[tool_name] = dataclasses.replace(t, deprecated=True)

    # -- lifecycle / health gating (docs/05 §7, docs/09 §4) --------------------------------
    def set_health(self, server: str, healthy: bool) -> None:
        self._health[server] = healthy

    def trip_breaker(self, tool_name: str) -> None:
        self._breaker_open.add(tool_name)

    def reset_breaker(self, tool_name: str) -> None:
        self._breaker_open.discard(tool_name)

    def describe(self, tool_name: str) -> Optional[ToolSpec]:
        t = self._tools.get(tool_name)
        if t is None or tool_name in self._breaker_open or not self._health.get(t.server, False):
            return None                                # retired/broken tools are not callable
        return t

    def all_active(self) -> list[ToolSpec]:
        return [t for n, t in self._tools.items() if self._is_selectable(n, t)]

    # -- dynamic discovery: hybrid retrieval, ranked (docs/05 §4) ---------------------------
    def discover(self, intent: str, domain_hint: str | None = None, k: int = 5) -> list[ToolSpec]:
        """Return a SHORT, ranked candidate list for an intent — not the whole catalog."""
        q = self._embed(intent)
        scored: list[tuple[float, ToolSpec]] = []
        for name, tool in self._tools.items():
            if not self._is_selectable(name, tool):
                continue
            if domain_hint and tool.domain != domain_hint:
                continue
            semantic = _cosine(q, tool._embedding)
            keyword = _keyword_overlap(intent, f"{tool.title} {tool.description}")
            # Blend relevance with operational quality so agents prefer good tools (docs/05 §6).
            score = (0.6 * semantic
                     + 0.2 * keyword
                     + 0.1 * tool.reliability
                     - 0.1 * _cost_penalty(tool.cost_hint)
                     - (0.2 if tool.deprecated else 0.0))    # steer away from sunsetting tools
            scored.append((score, tool))
        scored.sort(key=lambda s: s[0], reverse=True)
        return [t for _, t in scored[:k]]

    def _is_selectable(self, name: str, tool: ToolSpec) -> bool:
        return name not in self._breaker_open and self._health.get(tool.server, False)


# --------------------------------------------------------------------------- math helpers

def _cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _keyword_overlap(query: str, text: str) -> float:
    q = set(query.lower().split())
    t = set(text.lower().split())
    return len(q & t) / (len(q) or 1)


def _cost_penalty(hint: str) -> float:
    return {"low": 0.0, "medium": 0.5, "high": 1.0}.get(hint, 0.0)


# A thin client interface the gateway depends on (so the gateway is testable in isolation).
class RegistryClient:
    def __init__(self, registry: CapabilityRegistry):
        self._r = registry

    def describe(self, name: str) -> Optional[ToolSpec]:
        return self._r.describe(name)

    def discover(self, intent: str) -> list[ToolSpec]:
        return self._r.discover(intent)

    def all_active(self) -> list[ToolSpec]:
        return self._r.all_active()
