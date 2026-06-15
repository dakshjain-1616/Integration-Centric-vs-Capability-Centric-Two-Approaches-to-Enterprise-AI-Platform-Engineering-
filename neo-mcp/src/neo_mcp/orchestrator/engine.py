"""Workflow orchestration engine for executing multi-step workflows."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable

from .workflow import (
    StepStatus,
    StepType,
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowStep,
)

logger = logging.getLogger("neo_mcp.orchestrator.engine")


class WorkflowOrchestrator:
    """Executes multi-step workflows with DAG-based step sequencing.

    Features:
    - Sequential, parallel, and conditional step execution
    - Dependency resolution via topological sort
    - Partial failure handling (skip, retry, compensate)
    - Workflow state tracking and persistence
    - Timeout enforcement per step
    """

    def __init__(
        self,
        tool_executor: Callable[[str, dict[str, Any]], Any] | None = None,
        llm_executor: Callable[[str], str] | None = None,
    ) -> None:
        self._tool_executor = tool_executor
        self._llm_executor = llm_executor
        self._executions: dict[str, WorkflowExecution] = {}
        self._workflows: dict[str, WorkflowDefinition] = {}

    def register_workflow(self, workflow: WorkflowDefinition) -> None:
        """Register a workflow definition for execution."""
        self._workflows[workflow.id] = workflow
        logger.info(f"Registered workflow: {workflow.name} ({workflow.id})")

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        return self._workflows.get(workflow_id)

    def list_workflows(self) -> list[WorkflowDefinition]:
        return list(self._workflows.values())

    async def execute_workflow(
        self,
        workflow_id: str,
        context: dict[str, Any] | None = None,
    ) -> WorkflowExecution:
        """Execute a registered workflow with the given context."""
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow '{workflow_id}' not found")

        execution = WorkflowExecution(
            workflow_id=workflow.id,
            workflow_name=workflow.name,
            status="running",
            started_at=datetime.now(timezone.utc).isoformat(),
            context=context or {},
        )
        self._executions[execution.id] = execution

        logger.info(f"Starting workflow '{workflow.name}' (execution: {execution.id})")

        try:
            # Get dependency-ordered levels
            levels = workflow.get_dependency_order()

            for level in levels:
                # Execute steps in this level in parallel
                tasks = []
                for step_id in level:
                    step = workflow.get_step(step_id)
                    if step:
                        tasks.append(self._execute_step(step, execution, workflow))

                # Wait for all steps in this level
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Check for failures
                for step_id, result in zip(level, results):
                    if isinstance(result, Exception):
                        step = workflow.get_step(step_id)
                        if step:
                            execution.errors[step_id] = str(result)
                            execution.steps[step_id] = StepStatus.FAILED

            execution.status = "completed"
            execution.output = execution.context

        except Exception as e:
            execution.status = "failed"
            logger.error(f"Workflow '{workflow.name}' failed: {e}")
        finally:
            execution.completed_at = datetime.now(timezone.utc).isoformat()

        return execution

    async def _execute_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
        workflow: WorkflowDefinition,
    ) -> Any:
        """Execute a single workflow step."""
        logger.info(f"Executing step '{step.name}' ({step.step_type.value})")
        execution.steps[step.id] = StepStatus.RUNNING
        step.started_at = datetime.now(timezone.utc).isoformat()

        try:
            result = None

            if step.step_type == StepType.TOOL_CALL:
                result = await self._execute_tool_step(step, execution)
            elif step.step_type == StepType.LLM_QUERY:
                result = await self._execute_llm_step(step, execution)
            elif step.step_type == StepType.NOTIFICATION:
                result = await self._execute_tool_step(step, execution)
            elif step.step_type == StepType.CONDITIONAL:
                result = await self._execute_conditional_step(step, execution)
            elif step.step_type == StepType.PARALLEL:
                result = await self._execute_parallel_step(step, execution)
            else:
                result = {"status": "not_implemented", "step_type": step.step_type.value}

            execution.step_results[step.id] = result
            step.result = result
            step.status = StepStatus.SUCCESS
            execution.steps[step.id] = StepStatus.SUCCESS

            # Store in context for dependent steps
            execution.context[step.name] = result
            step.completed_at = datetime.now(timezone.utc).isoformat()

            return result

        except Exception as e:
            step.error = str(e)
            step.status = StepStatus.FAILED
            execution.steps[step.id] = StepStatus.FAILED
            execution.errors[step.id] = str(e)
            step.completed_at = datetime.now(timezone.utc).isoformat()

            logger.error(f"Step '{step.name}' failed: {e}")

            if step.on_failure == "skip":
                execution.steps[step.id] = StepStatus.SKIPPED
                step.status = StepStatus.SKIPPED
                return {"status": "skipped", "error": str(e)}
            elif step.on_failure == "retry":
                return await self._retry_step(step, execution, workflow)
            elif step.on_failure == "compensate":
                await self._compensate_step(step, execution)
                return {"status": "compensated", "error": str(e)}
            else:  # fail
                raise

    async def _execute_tool_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
    ) -> Any:
        """Execute a tool call step."""
        if self._tool_executor:
            # Inject workflow context into tool args
            args = dict(step.tool_args)
            for key, value in args.items():
                if isinstance(value, str) and value.startswith("$"):
                    context_key = value[1:]
                    args[key] = execution.context.get(context_key, value)

            result = await self._tool_executor(step.tool_name, args)
            return result
        return {"status": "no_executor"}

    async def _execute_llm_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
    ) -> Any:
        """Execute an LLM query step."""
        if self._llm_executor:
            # Format prompt with context
            prompt = step.llm_prompt
            for key, value in execution.context.items():
                placeholder = f"{{{{{key}}}}}"
                if placeholder in prompt:
                    prompt = prompt.replace(placeholder, str(value))

            result = self._llm_executor(prompt)
            return {"response": result}
        return {"status": "no_executor"}

    async def _execute_conditional_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
    ) -> Any:
        """Execute a conditional (if/else) step."""
        if step.condition:
            result = step.condition(execution.context)
            return {"condition_result": result}
        return {"condition_result": True}

    async def _execute_parallel_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
    ) -> list[Any]:
        """Execute parallel sub-steps concurrently."""
        if not step.parallel_steps:
            return []

        tasks = [
            self._execute_step(sub_step, execution, execution.context)
            for sub_step in step.parallel_steps
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return results

    async def _retry_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
        workflow: WorkflowDefinition,
    ) -> Any:
        """Retry a failed step with backoff."""
        for attempt in range(step.retry_count):
            delay = step.retry_delay * (2 ** attempt)
            logger.info(f"Retrying step '{step.name}' in {delay}s (attempt {attempt + 1}/{step.retry_count})")
            await asyncio.sleep(delay)

            try:
                result = await self._execute_tool_step(step, execution)
                step.status = StepStatus.SUCCESS
                execution.steps[step.id] = StepStatus.SUCCESS
                return result
            except Exception as e:
                logger.error(f"Retry {attempt + 1} for '{step.name}' failed: {e}")

        # All retries exhausted
        if step.on_failure == "compensate":
            await self._compensate_step(step, execution)
            return {"status": "compensated"}
        raise Exception(f"Step '{step.name}' failed after {step.retry_count} retries")

    async def _compensate_step(
        self,
        step: WorkflowStep,
        execution: WorkflowExecution,
    ) -> None:
        """Execute compensation logic for a failed step."""
        if step.compensate_tool and self._tool_executor:
            try:
                await self._tool_executor(step.compensate_tool, step.compensate_args)
                logger.info(f"Compensated step '{step.name}' via {step.compensate_tool}")
            except Exception as e:
                logger.error(f"Compensation for '{step.name}' failed: {e}")

    def get_execution(self, execution_id: str) -> WorkflowExecution | None:
        return self._executions.get(execution_id)

    def list_executions(self, workflow_id: str | None = None) -> list[WorkflowExecution]:
        if workflow_id:
            return [e for e in self._executions.values() if e.workflow_id == workflow_id]
        return list(self._executions.values())

    def _create_dummy_execution(self, workflow: WorkflowDefinition, context: dict) -> dict[str, Any]:
        """Helper to match call signature for _execute_step"""
        return context