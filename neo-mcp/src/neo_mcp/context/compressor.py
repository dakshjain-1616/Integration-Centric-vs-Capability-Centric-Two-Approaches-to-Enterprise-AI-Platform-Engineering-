"""Context compressor for summarizing long contexts to fit token budgets."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("neo_mcp.context.compressor")


class ContextCompressor:
    """Compresses conversation context by summarizing older messages.

    Uses a sliding window approach where older messages are compressed
    into summaries while recent messages are preserved in full.
    """

    def __init__(
        self,
        max_recent_messages: int = 10,
        compression_threshold: int = 20,
        summary_max_tokens: int = 500,
    ) -> None:
        self.max_recent_messages = max_recent_messages
        self.compression_threshold = compression_threshold
        self.summary_max_tokens = summary_max_tokens

    def compress_messages(
        self,
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Compress messages if they exceed the threshold.

        Returns a list where older messages are summarized and
        recent messages are preserved in full.
        """
        if len(messages) <= self.compression_threshold:
            return messages

        # Keep recent messages in full
        recent = messages[-self.max_recent_messages:]

        # Older messages to compress
        older = messages[:-self.max_recent_messages]

        # Create summary from older messages
        summary = self._summarize_messages(older)

        if summary:
            compressed = [{"role": "system", "content": f"[Compressed context summary]: {summary}"}]
            compressed.extend(recent)
            return compressed

        return recent

    def _summarize_messages(self, messages: list[dict[str, Any]]) -> str:
        """Create a compressed summary from a list of messages."""
        if not messages:
            return ""

        # Extract key information
        tool_calls = []
        user_queries = []
        tool_results = []
        assistant_responses = []

        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if isinstance(content, str):
                if role == "user":
                    user_queries.append(content)
                elif role == "assistant":
                    assistant_responses.append(content)
                elif role == "tool":
                    tool_results.append(content[:200])
                if msg.get("tool_calls"):
                    for tc in msg["tool_calls"]:
                        fn = tc.get("function", {})
                        tool_calls.append(f"{fn.get('name', 'unknown')}")

        return self._build_summary(
            user_queries=user_queries,
            assistant_responses=assistant_responses,
            tool_calls=tool_calls,
            tool_results=tool_results,
        )

    def _build_summary(
        self,
        user_queries: list[str],
        assistant_responses: list[str],
        tool_calls: list[str],
        tool_results: list[str],
    ) -> str:
        """Build a concise summary from message components."""
        parts = []

        if user_queries:
            # Deduplicate similar queries
            unique_queries = []
            for q in user_queries:
                if q not in unique_queries:
                    unique_queries.append(q)
            topics = ", ".join(unique_queries[:3])
            parts.append(f"Topics discussed: {topics}")

        if tool_calls:
            # Unique tool calls
            unique_tools = list(set(tool_calls))
            parts.append(f"Tools used: {', '.join(unique_tools)}")

        if assistant_responses:
            key_points = []
            for resp in assistant_responses:
                # Extract key points (first sentence or key phrases)
                sentences = resp.split(". ")
                if sentences:
                    key_points.append(sentences[0][:150])
            if key_points:
                parts.append(f"Key findings: {'; '.join(key_points[:2])}")

        # Message count
        total = len(user_queries) + len(assistant_responses) + len(tool_calls)
        parts.append(f"Total compressed messages: {total}")

        return " | ".join(parts) if parts else "Conversation history summarized"

    def estimate_tokens(self, messages: list[dict[str, Any]]) -> int:
        """Rough token estimation for a list of messages."""
        total = 0
        for msg in messages:
            content = msg.get("content", "")
            if isinstance(content, str):
                total += len(content.split()) * 1.3  # ~1.3 tokens per word
            else:
                total += 50
        return int(total)

    def should_compress(self, messages: list[dict[str, Any]], token_budget: int) -> bool:
        """Check if compression is needed based on token budget."""
        estimated = self.estimate_tokens(messages)
        return estimated > token_budget