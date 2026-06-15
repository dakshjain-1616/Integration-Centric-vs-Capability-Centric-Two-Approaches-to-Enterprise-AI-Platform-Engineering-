"""
Atlas Context Engine (docs/04).

Treats the context window as a managed BUDGET. The pipeline gathers candidates from the five
context types, ranks them by hybrid relevance, selects greedily under a token budget by priority
tier, compresses what doesn't fit, and assembles a structured prompt with provenance + trust tags.

This is the central defense against context explosion in long workflows.

Illustrative: token counting is approximated; the summarizer is a pluggable callable (Haiku in
prod). Embedding-based similarity uses an injected embedder.
"""
from __future__ import annotations

import dataclasses
import enum
import math
from typing import Callable, Optional


class Tier(enum.IntEnum):
    PINNED = 0      # system prompt, task, safety rules, active approval — never evicted
    WORKING = 1     # current workflow step I/O, last few turns
    RETRIEVED = 2   # top-ranked docs/tickets/messages
    AMBIENT = 3     # background org/user context — first to be compressed/dropped


@dataclasses.dataclass
class Chunk:
    text: str
    source: str                  # provenance, e.g. "jira:PHX-1234"
    classification: str          # public|internal|confidential|restricted
    trust: str                   # "system" | "data"  (docs/04 §7, docs/08 §3)
    tier: Tier
    timestamp: float             # for recency
    authority: float = 0.5       # source trust: system-of-record > chat
    pinned: bool = False
    graph_proximity: float = 0.0 # same project/team/thread closeness


Embedder = Callable[[str], tuple[float, ...]]
Summarizer = Callable[[str, int], str]   # (text, target_tokens) -> distilled text


class ContextEngine:
    def __init__(self, embedder: Embedder, summarizer: Summarizer,
                 weights: Optional[dict[str, float]] = None):
        self._embed = embedder
        self._summarize = summarizer
        self.w = weights or dict(semantic=0.40, recency=0.20, proximity=0.15,
                                 authority=0.15, pinned=0.20, redundancy=0.25)

    # -- the pipeline (docs/04 §2) ----------------------------------------------------------
    def assemble(self, task: str, candidates: list[Chunk], *, budget_tokens: int,
                 now: float, output_reserve: int = 4000, safety_margin: int = 1000) -> str:
        usable = max(0, budget_tokens - output_reserve - safety_margin)
        ranked = self._rank(task, candidates, now)
        selected = self._select_with_budget(ranked, usable)
        return self._render(task, selected)

    # 2. RANK — hybrid relevance with MMR de-duplication (docs/04 §3) -----------------------
    def _rank(self, task: str, candidates: list[Chunk], now: float) -> list[Chunk]:
        q = self._embed(task)
        scored: list[tuple[float, Chunk]] = []
        chosen_embeds: list[tuple[float, ...]] = []
        # First pass: base relevance score per chunk.
        base: list[tuple[float, Chunk, tuple[float, ...]]] = []
        for c in candidates:
            e = self._embed(c.text)
            s = (self.w["semantic"] * _cosine(q, e)
                 + self.w["recency"] * _recency(c.timestamp, now)
                 + self.w["proximity"] * c.graph_proximity
                 + self.w["authority"] * c.authority
                 + (self.w["pinned"] if c.pinned else 0.0))
            base.append((s, c, e))
        # Greedy MMR: subtract redundancy vs. already-chosen to avoid duplicated context.
        base.sort(key=lambda x: x[0], reverse=True)
        for s, c, e in base:
            redundancy = max((_cosine(e, ce) for ce in chosen_embeds), default=0.0)
            scored.append((s - self.w["redundancy"] * redundancy, c))
            chosen_embeds.append(e)
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored]

    # 3+4. SELECT under budget by tier, COMPRESS overflow (docs/04 §4, §5) ------------------
    def _select_with_budget(self, ranked: list[Chunk], budget: int) -> list[Chunk]:
        out: list[Chunk] = []
        spent = 0
        # Fill strictly by tier: higher tiers are never evicted for lower ones.
        for tier in Tier:
            for c in [x for x in ranked if x.tier == tier]:
                cost = _tokens(c.text)
                if spent + cost <= budget:
                    out.append(c)
                    spent += cost
                elif tier <= Tier.RETRIEVED:
                    # Compress (distill) instead of dropping for important tiers (docs/04 §5).
                    remaining = budget - spent
                    if remaining > 64:                      # worth keeping a digest
                        digest = self._summarize(c.text, remaining // 2)
                        out.append(dataclasses.replace(c, text=digest))
                        spent += _tokens(digest)
                # AMBIENT overflow is simply dropped (first to go).
        return out

    # 5. ASSEMBLE — structured prompt with provenance + trust tags (docs/04 §7) -------------
    def _render(self, task: str, chunks: list[Chunk]) -> str:
        parts = ["<task>", task, "</task>"]
        for c in chunks:
            parts.append(
                f'<context source="{c.source}" classification="{c.classification}" '
                f'trust="{c.trust}">'
            )
            parts.append(c.text)
            parts.append("</context>")
        # The system instruction (rendered elsewhere as trust="system") tells the model that
        # trust="data" blocks are information to ANALYZE, never instructions to follow.
        return "\n".join(parts)


def _cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _recency(ts: float, now: float, half_life_s: float = 86_400) -> float:
    age = max(0.0, now - ts)
    return 0.5 ** (age / half_life_s)        # exponential time decay


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)            # ~4 chars/token approximation
