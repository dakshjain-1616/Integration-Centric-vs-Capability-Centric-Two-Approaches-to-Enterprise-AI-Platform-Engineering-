"""Task delegation patterns for multi-agent coordination (direct, broadcast, auction)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

logger = logging.getLogger("neo_mcp.multiagent.delegation")


class DelegationPattern(str, Enum):
    DIRECT_ASSIGNMENT = "direct_assignment"
    BROADCAST = "broadcast"
    AUCTION = "auction"


@dataclass
class TaskDelegation:
    """A task delegation record."""
    id: str = ""
    task_id: str = ""
    task_description: str = ""
    pattern: DelegationPattern = DelegationPattern.DIRECT_ASSIGNMENT
    source_agent: str = ""
    target_agents: list[str] = field(default_factory=list)
    status: str = "pending"
    result: Any = None
    error: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = f"del_{uuid.uuid4().hex[:12]}"


@dataclass
class AuctionBid:
    """A bid in an auction-style delegation."""
    agent_name: str
    bid_amount: float  # Lower is better (cost)
    confidence: float  # 0.0 to 1.0
    estimated_duration_seconds: float = 60.0
    reasoning: str = ""


class DelegationManager:
    """Manages task delegation between agents using different patterns."""

    def __init__(self) -> None:
        self._delegations: dict[str, TaskDelegation] = {}

    def direct_assign(
        self,
        task_description: str,
        source_agent: str,
        target_agent: str,
        task_id: str = "",
    ) -> TaskDelegation:
        """Directly assign a task to a specific agent."""
        delegation = TaskDelegation(
            task_id=task_id or f"task_{uuid.uuid4().hex[:8]}",
            task_description=task_description,
            pattern=DelegationPattern.DIRECT_ASSIGNMENT,
            source_agent=source_agent,
            target_agents=[target_agent],
        )
        self._delegations[delegation.id] = delegation
        logger.info(f"Direct assignment: {source_agent} -> {target_agent}: {task_description[:50]}")
        return delegation

    def broadcast(
        self,
        task_description: str,
        source_agent: str,
        target_agents: list[str],
        task_id: str = "",
    ) -> TaskDelegation:
        """Broadcast a task to all target agents."""
        delegation = TaskDelegation(
            task_id=task_id or f"task_{uuid.uuid4().hex[:8]}",
            task_description=task_description,
            pattern=DelegationPattern.BROADCAST,
            source_agent=source_agent,
            target_agents=target_agents,
        )
        self._delegations[delegation.id] = delegation
        logger.info(f"Broadcast: {source_agent} -> {target_agents}: {task_description[:50]}")
        return delegation

    def auction(
        self,
        task_description: str,
        source_agent: str,
        candidate_agents: list[str],
        bid_evaluator: Callable[[str, AuctionBid], float] | None = None,
        task_id: str = "",
    ) -> TaskDelegation:
        """Run an auction to select the best agent for a task.

        Each agent submits a bid (cost + confidence), and the best
        bid is selected based on the evaluator function.
        """
        # Simulate bids from candidates
        import random
        bids: list[tuple[str, AuctionBid]] = []
        for agent in candidate_agents:
            bid = AuctionBid(
                agent_name=agent,
                bid_amount=random.uniform(1.0, 10.0),
                confidence=random.uniform(0.5, 1.0),
                estimated_duration_seconds=random.uniform(10, 120),
                reasoning=f"Agent {agent} has relevant capabilities for this task",
            )
            bids.append((agent, bid))

        # Evaluate bids
        if bid_evaluator:
            scored_bids = [(bid_evaluator(agent, bid), agent, bid) for agent, bid in bids]
            scored_bids.sort(key=lambda x: x[0], reverse=True)
            winner = scored_bids[0][1]
        else:
            # Default: pick highest confidence / lowest cost
            best_score = -float("inf")
            winner = candidate_agents[0]
            for agent, bid in bids:
                score = bid.confidence * 10 - bid.bid_amount
                if score > best_score:
                    best_score = score
                    winner = agent

        delegation = TaskDelegation(
            task_id=task_id or f"task_{uuid.uuid4().hex[:8]}",
            task_description=task_description,
            pattern=DelegationPattern.AUCTION,
            source_agent=source_agent,
            target_agents=[winner],
            metadata={"bids": [(a, b.__dict__) for a, b in bids]},
        )
        self._delegations[delegation.id] = delegation
        logger.info(f"Auction won by {winner}: {task_description[:50]}")
        return delegation

    def complete_delegation(self, delegation_id: str, result: Any) -> bool:
        """Mark a delegation as completed with its result."""
        delegation = self._delegations.get(delegation_id)
        if delegation:
            delegation.status = "completed"
            delegation.result = result
            delegation.completed_at = datetime.now(timezone.utc).isoformat()
            return True
        return False

    def get_delegation(self, delegation_id: str) -> TaskDelegation | None:
        return self._delegations.get(delegation_id)

    def list_delegations(
        self,
        source_agent: str | None = None,
        target_agent: str | None = None,
    ) -> list[TaskDelegation]:
        results = list(self._delegations.values())
        if source_agent:
            results = [d for d in results if d.source_agent == source_agent]
        if target_agent:
            results = [d for d in results if target_agent in d.target_agents]
        return results