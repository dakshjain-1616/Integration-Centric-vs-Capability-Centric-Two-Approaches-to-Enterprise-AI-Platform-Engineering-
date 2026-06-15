"""Context relevance prioritizer for ranking context items by importance."""

from __future__ import annotations

import time
from typing import Any


class ContextPrioritizer:
    """Ranks context items by relevance to the current query.

    Uses scoring based on recency, keyword overlap, and importance
    to determine which context items are most relevant.
    """

    def __init__(
        self,
        recency_weight: float = 0.3,
        keyword_weight: float = 0.4,
        importance_weight: float = 0.3,
    ) -> None:
        self.recency_weight = recency_weight
        self.keyword_weight = keyword_weight
        self.importance_weight = importance_weight

    def prioritize_context(
        self,
        query: str,
        context_items: list[dict[str, Any]],
        max_items: int = 15,
    ) -> list[dict[str, Any]]:
        """Rank context items by relevance to the query.

        Args:
            query: The current user query
            context_items: List of context items with 'content', 'timestamp', 'importance' keys
            max_items: Maximum number of items to return

        Returns:
            Ranked list of context items with added 'relevance_score' field
        """
        if not context_items:
            return []

        query_lower = query.lower()
        query_keywords = set(query_lower.split())

        scored_items = []
        for item in context_items:
            score = self._calculate_score(item, query_lower, query_keywords)
            item["relevance_score"] = round(score, 3)
            scored_items.append((score, item))

        # Sort by score descending
        scored_items.sort(key=lambda x: x[0], reverse=True)

        return [item for _, item in scored_items[:max_items]]

    def _calculate_score(
        self,
        item: dict[str, Any],
        query_lower: str,
        query_keywords: set[str],
    ) -> float:
        """Calculate a relevance score for a single context item."""
        content = item.get("content", "")
        if isinstance(content, str):
            content_lower = content.lower()
        else:
            content_lower = str(content).lower()

        # Keyword overlap score
        content_keywords = set(content_lower.split())
        if query_keywords:
            overlap = len(query_keywords & content_keywords)
            keyword_score = overlap / len(query_keywords)
        else:
            keyword_score = 0.0

        # Direct query match bonus
        if query_lower in content_lower:
            keyword_score += 0.5

        # Recency score (0.0 to 1.0, based on how recent)
        timestamp = item.get("timestamp", 0)
        if isinstance(timestamp, str):
            try:
                timestamp = time.mktime(time.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ"))
            except (ValueError, OSError):
                timestamp = 0
        age_hours = (time.time() - timestamp) / 3600 if timestamp else 24
        recency_score = max(0.0, 1.0 - (age_hours / 48.0))  # Decay over 48 hours

        # Importance score (from metadata)
        importance = item.get("importance", item.get("metadata", {}).get("importance", 0.5))
        importance_score = float(importance)

        # Weighted combination
        return (
            self.keyword_weight * keyword_score
            + self.recency_weight * recency_score
            + self.importance_weight * importance_score
        )

    def filter_by_token_budget(
        self,
        items: list[dict[str, Any]],
        max_tokens: int = 4000,
    ) -> list[dict[str, Any]]:
        """Filter items to fit within a token budget.

        Takes the highest-scored items that fit within the budget.
        """
        total_tokens = 0
        filtered = []

        for item in items:
            content = item.get("content", "")
            tokens = len(str(content).split()) * 1.3
            if total_tokens + tokens <= max_tokens:
                filtered.append(item)
                total_tokens += tokens
            else:
                break

        return filtered