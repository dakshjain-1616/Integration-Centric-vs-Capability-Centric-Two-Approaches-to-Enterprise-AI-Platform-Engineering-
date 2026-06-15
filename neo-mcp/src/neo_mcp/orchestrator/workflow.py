"""Workflow definitions and step sequencing."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable


class StepType(str, Enum):
    TOOL_CALL = "tool_call"
    LLM_QUERY = "llm_query"
    CONDITIONAL = "conditional"
    PARALLEL = "parallel"
    SUB_WORKFLOW = "sub_workflow"
    HUMAN_INPUT = "human_input"
    NOTIFICATION = "notification"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    COMPENSATED = "compensated"


@dataclass
class WorkflowStep:
    """A single step in a workflow definition."""
    id: str = ""
    name: str = ""
    step_type: StepType = StepType.TOOL_CALL
    tool_name: str = ""
    tool_args: dict[str, Any] = field(default_factory=dict)
    llm_prompt: str = ""
    condition: Callable[..., bool] | None = None
    parallel_steps: list[WorkflowStep] | None = None
    sub_workflow_id: str = ""
    depends_on: list[str] = field(default_factory=list)
    timeout_seconds: int = 60
    retry_count: int = 0
    retry_delay: float = 1.0
    on_failure: str = "fail"  # "fail", "skip", "retry", "compensate"
    compensate_tool: str = ""
    compensate_args: dict[str, Any] = field(default_factory=dict)
    status: StepStatus = StepStatus.PENDING
    result: Any = None
    error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"step_{uuid.uuid4().hex[:8]}"


@dataclass
class WorkflowDefinition:
    """A complete workflow definition with multiple steps."""
    id: str = ""
    name: str = ""
    description: str = ""
    version: str = "1.0.0"
    steps: list[WorkflowStep] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"wf_{uuid.uuid4().hex[:12]}"

    def add_step(self, step: WorkflowStep) -> WorkflowStep:
        self.steps.append(step)
        return step

    def get_step(self, step_id: str) -> WorkflowStep | None:
        for step in self.steps:
            if step.id == step_id:
                return step
        return None

    def get_dependency_order(self) -> list[list[str]]:
        """Get steps in dependency order (topological sort levels)."""
        # Build dependency graph
        depends_on: dict[str, set[str]] = {}
        for step in self.steps:
            depends_on[step.id] = set(step.depends_on)

        # Kahn's algorithm for topological sort with levels
        levels: list[list[str]] = []
        remaining = {s.id for s in self.steps}

        while remaining:
            current_level = [
                sid for sid in remaining
                if not depends_on.get(sid, set()) & remaining
            ]
            if not current_level:
                # Circular dependency - add remaining anyway
                current_level = list(remaining)
            levels.append(current_level)
            remaining -= set(current_level)

        return levels


@dataclass
class WorkflowExecution:
    """Records the execution state of a workflow."""
    id: str = ""
    workflow_id: str = ""
    workflow_name: str = ""
    status: str = "pending"
    started_at: str = ""
    completed_at: str | None = None
    steps: dict[str, StepStatus] = field(default_factory=dict)
    step_results: dict[str, Any] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    context: dict[str, Any] = field(default_factory=dict)
    output: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"exec_{uuid.uuid4().hex[:12]}"


def create_tool_step(
    name: str,
    tool_name: str,
    tool_args: dict[str, Any] = None,
    depends_on: list[str] | None = None,
    on_failure: str = "fail",
    retry_count: int = 0,
) -> WorkflowStep:
    """Convenience function to create a tool-call workflow step."""
    return WorkflowStep(
        name=name,
        step_type=StepType.TOOL_CALL,
        tool_name=tool_name,
        tool_args=tool_args or {},
        depends_on=depends_on or [],
        on_failure=on_failure,
        retry_count=retry_count,
    )


def create_llm_step(
    name: str,
    prompt: str,
    depends_on: list[str] | None = None,
) -> WorkflowStep:
    """Convenience function to create an LLM query step."""
    return WorkflowStep(
        name=name,
        step_type=StepType.LLM_QUERY,
        llm_prompt=prompt,
        depends_on=depends_on or [],
    )


def create_notification_step(
    name: str,
    message: str,
    channel: str = "default",
    depends_on: list[str] | None = None,
) -> WorkflowStep:
    """Convenience function to create a notification step."""
    return WorkflowStep(
        name=name,
        step_type=StepType.NOTIFICATION,
        tool_name="send_message",
        tool_args={"channel": channel, "text": message},
        depends_on=depends_on or [],
    )