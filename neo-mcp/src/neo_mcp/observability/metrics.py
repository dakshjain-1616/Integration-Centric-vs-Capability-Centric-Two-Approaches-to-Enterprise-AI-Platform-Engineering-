"""Metrics collection for the MCP platform — counters, histograms, gauges."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MetricSnapshot:
    """A snapshot of metrics at a point in time."""
    timestamp: float = field(default_factory=time.time)
    counters: dict[str, int] = field(default_factory=dict)
    gauges: dict[str, float] = field(default_factory=dict)
    histograms: dict[str, list[float]] = field(default_factory=dict)


class MetricsCollector:
    """Collects metrics for the platform: counters, histograms, and gauges."""

    def __init__(self) -> None:
        self._counters: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, list[float]] = defaultdict(list)
        self._max_histogram_buckets = 1000

    def increment(self, name: str, value: int = 1, tags: dict[str, str] | None = None) -> None:
        """Increment a counter metric."""
        key = self._tagged_name(name, tags)
        self._counters[key] += value

    def gauge(self, name: str, value: float, tags: dict[str, str] | None = None) -> None:
        """Set a gauge metric to a value."""
        key = self._tagged_name(name, tags)
        self._gauges[key] = value

    def histogram(self, name: str, value: float, tags: dict[str, str] | None = None) -> None:
        """Record a value in a histogram."""
        key = self._tagged_name(name, tags)
        bucket = self._histograms[key]
        bucket.append(value)
        # Trim to prevent memory leak
        if len(bucket) > self._max_histogram_buckets:
            self._histograms[key] = bucket[-self._max_histogram_buckets:]

    def _tagged_name(self, name: str, tags: dict[str, str] | None) -> str:
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}[{tag_str}]"

    def snapshot(self) -> MetricSnapshot:
        """Take a snapshot of all current metrics."""
        return MetricSnapshot(
            counters=dict(self._counters),
            gauges=dict(self._gauges),
            histograms=dict(self._histograms),
        )

    def get_counter(self, name: str, tags: dict[str, str] | None = None) -> int:
        return self._counters.get(self._tagged_name(name, tags), 0)

    def reset(self) -> None:
        self._counters.clear()
        self._gauges.clear()
        self._histograms.clear()