"""Context memory store with working/episodic/semantic tiers."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MemoryItem:
    """A single memory item."""
    id: str = ""
    content: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    importance: float = 1.0  # 0.0 to 1.0
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)

    def access(self) -> None:
        self.access_count += 1
        self.last_accessed = time.time()


class WorkingMemory:
    """Short-term memory for current session context."""

    def __init__(self, max_items: int = 50) -> None:
        self._items: list[MemoryItem] = []
        self._max_items = max_items

    def add(self, content: str, metadata: dict[str, Any] | None = None) -> MemoryItem:
        item = MemoryItem(
            id=f"wm_{int(time.time() * 1000)}",
            content=content,
            metadata=metadata or {},
        )
        self._items.append(item)
        if len(self._items) > self._max_items:
            # Remove least recently accessed
            self._items.sort(key=lambda x: x.last_accessed)
            self._items = self._items[-self._max_items:]
        return item

    def get_recent(self, n: int = 10) -> list[MemoryItem]:
        return self._items[-n:]

    def search(self, query: str) -> list[MemoryItem]:
        q = query.lower()
        return [i for i in self._items if q in i.content.lower()]

    def clear(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


class EpisodicMemory:
    """Long-term memory for past sessions/episodes."""

    def __init__(self, max_episodes: int = 100) -> None:
        self._episodes: list[dict[str, Any]] = []
        self._max_episodes = max_episodes

    def store_episode(self, summary: str, details: dict[str, Any] | None = None) -> None:
        self._episodes.append({
            "summary": summary,
            "details": details or {},
            "timestamp": time.time(),
        })
        if len(self._episodes) > self._max_episodes:
            self._episodes = self._episodes[-self._max_episodes:]

    def recall(self, query: str) -> list[dict[str, Any]]:
        q = query.lower()
        return [
            e for e in self._episodes
            if q in e["summary"].lower() or any(q in str(v).lower() for v in e["details"].values())
        ]

    def recent(self, n: int = 5) -> list[dict[str, Any]]:
        return self._episodes[-n:]

    def __len__(self) -> int:
        return len(self._episodes)


class SemanticMemory:
    """Knowledge base memory storing extracted facts and concepts."""

    def __init__(self) -> None:
        self._facts: dict[str, list[dict[str, Any]]] = {}

    def store_fact(self, topic: str, fact: str, source: str = "", confidence: float = 1.0) -> None:
        if topic not in self._facts:
            self._facts[topic] = []
        self._facts[topic].append({
            "fact": fact,
            "source": source,
            "confidence": confidence,
            "timestamp": time.time(),
        })

    def query(self, topic: str) -> list[dict[str, Any]]:
        results = []
        q = topic.lower()
        for t, facts in self._facts.items():
            if q in t.lower():
                results.extend(facts)
            else:
                # Also search in fact content
                for f in facts:
                    if q in f.get("fact", "").lower():
                        results.append(f)
        return results

    def get_all_topics(self) -> list[str]:
        return list(self._facts.keys())

    def clear(self) -> None:
        self._facts.clear()

    def __len__(self) -> int:
        return sum(len(v) for v in self._facts.values())


class MemoryStore:
    """Unified memory store with working, episodic, and semantic tiers."""

    def __init__(self) -> None:
        self.working = WorkingMemory()
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()

    def store_interaction(
        self,
        content: str,
        metadata: dict[str, Any] | None = None,
        episode_summary: str | None = None,
        facts: list[tuple[str, str]] | None = None,
    ) -> None:
        """Store an interaction across all relevant memory tiers."""
        self.working.add(content, metadata)
        if episode_summary:
            self.episodic.store_episode(episode_summary, metadata)
        if facts:
            for topic, fact in facts:
                source = metadata.get("source", "") if metadata else ""
                self.semantic.store_fact(topic, fact, source=source)

    def search_all(self, query: str) -> dict[str, list[Any]]:
        return {
            "working": self.working.search(query),
            "episodic": self.episodic.recall(query),
            "semantic": self.semantic.query(query),
        }

    def get_stats(self) -> dict[str, int]:
        return {
            "working_items": len(self.working),
            "episodes": len(self.episodic),
            "facts": len(self.semantic),
        }