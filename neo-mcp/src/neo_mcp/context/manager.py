"""Context window manager with token budget enforcement."""

from __future__ import annotations

from typing import Any

from .compressor import ContextCompressor
from .memory import MemoryStore
from .prioritizer import ContextPrioritizer


class ContextManager:
    """Manages the context window for an agent session.

    Coordinates compression, prioritization, and memory to keep
    context within token budgets while preserving relevant information.
    """

    def __init__(
        self,
        max_tokens: int = 8000,
        max_recent_messages: int = 10,
    ) -> None:
        self.max_tokens = max_tokens
        self.compressor = ContextCompressor(max_recent_messages=max_recent_messages)
        self.prioritizer = ContextPrioritizer()
        self.memory = MemoryStore()

    def process_messages(
        self,
        messages: list[dict[str, Any]],
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        """Process messages through the full context pipeline.

        1. Check if compression is needed (token budget)
        2. Compress if exceeding budget
        3. Prioritize context items if query provided
        4. Return optimized context
        """
        # Step 1: Check token budget
        estimated = self.compressor.estimate_tokens(messages)

        if estimated > self.max_tokens:
            # Step 2: Compress
            messages = self.compressor.compress_messages(messages)

        # Step 3: If we have a query and context items, prioritize
        if query and len(messages) > 5:
            # Convert messages to context items for prioritization
            context_items = []
            for msg in messages:
                context_items.append({
                    "content": msg.get("content", ""),
                    "timestamp": msg.get("timestamp", 0),
                    "importance": 0.5,
                    "role": msg.get("role", ""),
                })

            prioritized = self.prioritizer.prioritize_context(query, context_items)
            self.prioritizer.filter_by_token_budget(prioritized, self.max_tokens)

        return messages

    def store_interaction(
        self,
        content: str,
        metadata: dict[str, Any] | None = None,
        episode_summary: str | None = None,
        facts: list[tuple[str, str]] | None = None,
    ) -> None:
        """Store an interaction across memory tiers."""
        self.memory.store_interaction(content, metadata, episode_summary, facts)

    def search_memory(self, query: str) -> dict[str, list[Any]]:
        """Search across all memory tiers."""
        return self.memory.search_all(query)

    def get_context_for_query(
        self,
        query: str,
        messages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Get optimized context for a specific query.

        Returns processed messages plus relevant memory items.
        """
        processed = self.process_messages(messages, query)

        # Search memory for relevant items
        memory_results = self.search_memory(query)

        return {
            "messages": processed,
            "memory": memory_results,
            "stats": {
                "total_messages": len(messages),
                "compressed_messages": len(processed),
                "memory_items_found": sum(len(v) for v in memory_results.values()),
            },
        }

    def get_stats(self) -> dict[str, int]:
        """Get context manager statistics."""
        memory_stats = self.memory.get_stats()
        memory_stats["max_tokens"] = self.max_tokens
        return memory_stats