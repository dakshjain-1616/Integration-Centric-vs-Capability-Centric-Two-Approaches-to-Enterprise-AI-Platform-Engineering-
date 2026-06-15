"""Multi-Agent Coordinator — routes tasks to specialized agents with delegation patterns."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .delegation import DelegationManager, DelegationPattern
from .specialized_agents import BaseSpecializedAgent

logger = logging.getLogger("neo_mcp.multiagent.coordinator")


@dataclass
class DelegationRequest:
    """A request to delegate a task to one or more agents."""
    id: str = ""
    task_description: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    required_capabilities: list[str] = field(default_factory=list)
    pattern: DelegationPattern = DelegationPattern.DIRECT_ASSIGNMENT
    target_agents: list[str] | None = None  # None means discover automatically
    status: str = "pending"
    result: Any = None
    errors: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"req_{uuid.uuid4().hex[:12]}"


class MultiAgentCoordinator:
    """Coordinates multiple specialized agents to complete complex tasks.

    Supports:
    - Agent discovery via capability matching
    - Task delegation (direct, broadcast, auction)
    - Result aggregation from multiple agents
    """

    def __init__(self) -> None:
        self._agents: dict[str, BaseSpecializedAgent] = {}
        self._delegation_manager = DelegationManager()
        self._requests: dict[str, DelegationRequest] = {}

    def register_agent(self, agent: BaseSpecializedAgent) -> None:
        """Register a specialized agent with the coordinator."""
        self._agents[agent.name] = agent
        logger.info(f"Registered agent: {agent.name}")

    def get_agent(self, name: str) -> BaseSpecializedAgent | None:
        return self._agents.get(name)

    def list_agents(self) -> list[dict[str, Any]]:
        """List all registered agents with their capabilities."""
        result = []
        for name, agent in self._agents.items():
            result.append({
                "name": name,
                "description": agent.description,
                "capabilities": [{"name": c.name, "description": c.description} for c in agent.capabilities],
            })
        return result

    def discover_agents_for_task(self, task_description: str, required_capabilities: list[str] | None = None) -> list[BaseSpecializedAgent]:
        """Discover agents capable of handling a task based on required capabilities."""
        if not required_capabilities:
            # If no capabilities specified, try to match via keyword heuristics
            task_lower = task_description.lower()
            matched = []
            for agent in self._agents.values():
                for cap in agent.capabilities:
                    if any(word in task_lower for word in cap.name.lower().split("_")):
                        if agent not in matched:
                            matched.append(agent)
                        break
            return matched

        matched = []
        for agent in self._agents.values():
            agent_cap_names = {c.name for c in agent.capabilities}
            if all(cap in agent_cap_names for cap in required_capabilities):
                matched.append(agent)
        return matched

    async def delegate_task(
        self,
        task_description: str,
        context: dict[str, Any] | None = None,
        required_capabilities: list[str] | None = None,
        pattern: str = "auto",
        target_agents: list[str] | None = None,
    ) -> DelegationRequest:
        """Delegate a task to appropriate agent(s) using the specified pattern.

        Args:
            task_description: What needs to be done
            context: Additional context for execution
            required_capabilities: Filter agents by these capabilities
            pattern: "auto", "direct", "broadcast", or "auction"
            target_agents: Specific agent names (overrides discovery)

        Returns:
            DelegationRequest with results populated
        """
        request = DelegationRequest(
            task_description=task_description,
            context=context or {},
            required_capabilities=required_capabilities or [],
        )

        # Determine target agents
        if target_agents:
            agents = [self._agents.get(name) for name in target_agents if name in self._agents]
        elif required_capabilities:
            agents = self.discover_agents_for_task(task_description, required_capabilities)
        else:
            agents = self.discover_agents_for_task(task_description)

        if not agents:
            request.status = "failed"
            request.errors.append("No capable agents found")
            self._requests[request.id] = request
            logger.warning(f"No agents capable of: {task_description[:50]}")
            return request

        agent_names = [a.name for a in agents]

        # Determine delegation pattern
        if pattern == "auto":
            if len(agents) == 1:
                use_pattern = DelegationPattern.DIRECT_ASSIGNMENT
            elif len(agents) <= 3:
                use_pattern = DelegationPattern.BROADCAST
            else:
                use_pattern = DelegationPattern.AUCTION
        else:
            use_pattern = DelegationPattern(pattern)

        request.pattern = use_pattern
        request.target_agents = agent_names
        request.status = "in_progress"

        # Execute delegation
        try:
            if use_pattern == DelegationPattern.DIRECT_ASSIGNMENT:
                delegation = self._delegation_manager.direct_assign(
                    task_description=task_description,
                    source_agent="Coordinator",
                    target_agent=agent_names[0],
                    task_id=request.id,
                )
                result = await agents[0].execute(task_description, context=context)
                self._delegation_manager.complete_delegation(delegation.id, result)
                request.result = {agent_names[0]: result}

            elif use_pattern == DelegationPattern.BROADCAST:
                delegation = self._delegation_manager.broadcast(
                    task_description=task_description,
                    source_agent="Coordinator",
                    target_agents=agent_names,
                    task_id=request.id,
                )
                results: dict[str, Any] = {}
                for agent in agents:
                    try:
                        agent_result = await agent.execute(task_description, context=context)
                        results[agent.name] = agent_result
                    except Exception as e:
                        results[agent.name] = {"error": str(e)}
                        request.errors.append(f"{agent.name}: {e!s}")
                self._delegation_manager.complete_delegation(delegation.id, results)
                request.result = results

            elif use_pattern == DelegationPattern.AUCTION:
                delegation = self._delegation_manager.auction(
                    task_description=task_description,
                    source_agent="Coordinator",
                    candidate_agents=agent_names,
                    task_id=request.id,
                )
                winner_name = delegation.target_agents[0]
                winner = self._agents.get(winner_name)
                if winner:
                    result = await winner.execute(task_description, context=context)
                    self._delegation_manager.complete_delegation(delegation.id, result)
                    request.result = {winner_name: result}

            request.status = "completed"
        except Exception as e:
            request.status = "failed"
            request.errors.append(str(e))
            logger.error(f"Delegation failed for task '{task_description[:50]}': {e}")

        self._requests[request.id] = request
        return request

    def aggregate_results(self, requests: list[DelegationRequest]) -> dict[str, Any]:
        """Aggregate results from multiple delegation requests into a unified view."""
        aggregated: dict[str, Any] = {
            "summary": {},
            "details": [],
            "total_requests": len(requests),
            "completed": sum(1 for r in requests if r.status == "completed"),
            "failed": sum(1 for r in requests if r.status == "failed"),
        }
        for req in requests:
            entry = {
                "task": req.task_description,
                "status": req.status,
                "agents": req.target_agents or [],
                "result": req.result,
                "errors": req.errors,
            }
            aggregated["details"].append(entry)
            if req.result:
                for agent_name, agent_result in (req.result.items() if isinstance(req.result, dict) else [("unknown", req.result)]):
                    if isinstance(agent_result, dict):
                        for key in ("findings", "summary", "report", "conclusion"):
                            if key in agent_result:
                                aggregated["summary"][agent_name] = agent_result[key]
                                break
        return aggregated