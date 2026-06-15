"""Distributed tracing for workflows and tool calls."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Span:
    """A single span in a distributed trace."""
    span_id: str = ""
    parent_span_id: str | None = None
    trace_id: str = ""
    name: str = ""
    start_time: float = 0.0
    end_time: float | None = None
    status: str = "started"
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.span_id:
            self.span_id = f"span_{uuid.uuid4().hex[:12]}"
        if not self.trace_id:
            self.trace_id = f"trace_{uuid.uuid4().hex[:12]}"
        if not self.start_time:
            self.start_time = time.time()

    @property
    def duration_ms(self) -> float:
        end = self.end_time or time.time()
        return (end - self.start_time) * 1000

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        self.events.append({
            "name": name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attributes": attributes or {},
        })


@dataclass
class Trace:
    """A complete trace consisting of multiple spans."""
    trace_id: str = ""
    root_span_id: str = ""
    spans: dict[str, Span] = field(default_factory=dict)
    start_time: float = field(default_factory=time.time)
    end_time: float | None = None
    name: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.trace_id:
            self.trace_id = f"trace_{uuid.uuid4().hex[:12]}"

    @property
    def duration_ms(self) -> float:
        end = self.end_time or time.time()
        return (end - self.start_time) * 1000

    @property
    def status(self) -> str:
        if not self.spans:
            return "empty"
        if any(s.status == "error" for s in self.spans.values()):
            return "error"
        if all(s.status == "completed" for s in self.spans.values()):
            return "completed"
        return "in_progress"


class Tracer:
    """Simple distributed tracer for workflows and tool calls."""

    def __init__(self) -> None:
        self._traces: dict[str, Trace] = {}

    def start_trace(self, name: str, attributes: dict[str, Any] | None = None) -> Trace:
        trace = Trace(name=name, attributes=attributes or {})
        self._traces[trace.trace_id] = trace
        return trace

    def start_span(self, name: str, trace_id: str, parent_span_id: str | None = None, attributes: dict[str, Any] | None = None) -> Span:
        span = Span(
            name=name,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            attributes=attributes or {},
        )
        trace = self._traces.get(trace_id)
        if trace:
            trace.spans[span.span_id] = span
            if parent_span_id is None:
                trace.root_span_id = span.span_id
        return span

    def end_span(self, span: Span, status: str = "completed") -> None:
        span.end_time = time.time()
        span.status = status

    def end_trace(self, trace: Trace, status: str = "completed") -> None:
        trace.end_time = time.time()

    def get_trace(self, trace_id: str) -> Trace | None:
        return self._traces.get(trace_id)

    def list_traces(self, limit: int = 10) -> list[Trace]:
        return list(self._traces.values())[-limit:]

    def summary(self) -> dict[str, Any]:
        traces = self.list_traces()
        return {
            "total_traces": len(self._traces),
            "total_spans": sum(len(t.spans) for t in self._traces.values()),
            "recent_traces": [
                {
                    "trace_id": t.trace_id,
                    "name": t.name,
                    "status": t.status,
                    "duration_ms": round(t.duration_ms, 2),
                    "span_count": len(t.spans),
                }
                for t in traces[-5:]
            ],
        }