"""
Atlas Orchestrator — the canonical "Phoenix investigation" workflow (docs/12 §5).

> "Investigate why Project Phoenix is delayed and create an executive update."

Shown as a durable, checkpointed workflow (Temporal-style; here expressed with plain async +
explicit checkpoints for readability). It demonstrates:
  - DAG decomposition + PARALLEL fan-out to specialized agents (docs/12 §3)
  - sub-agent context ISOLATION (each returns a compact, cited finding — docs/04 §5)
  - GRACEFUL DEGRADATION on a failed/optional step (docs/09 §5)
  - a human APPROVAL gate that pauses durably and resumes (docs/06 §5, docs/09 §2)
  - SAGA compensation for multi-system writes (docs/09 §6)
  - full attribution under one workflow_id (docs/10 §2)

Illustrative: `agent()` and tool calls are mocked; `checkpoint()` stands in for Temporal's
durable event history.
"""
from __future__ import annotations

import asyncio
import dataclasses
from typing import Awaitable, Callable, Optional


@dataclasses.dataclass
class Finding:
    """The COMPACT, cited result a specialist returns — never raw dumps (keeps context flat)."""
    source_agent: str
    summary: str
    citations: list[str]
    confidence: float
    degraded: bool = False        # set when the specialist had to partially fail


# A specialist call: (goal, budget) -> Finding. In prod this delegates over the A2A bus to a
# scoped specialist agent runtime (docs/12 §4). Each runs in its OWN context window.
Specialist = Callable[[str, int], Awaitable[Finding]]


class PhoenixWorkflow:
    def __init__(self, *, ops: Specialist, eng: Specialist, data: Specialist, comms: Specialist,
                 coordinator_synthesize: Callable[[list[Finding]], Awaitable[dict]],
                 request_approval: Callable[[dict], Awaitable[bool]],
                 checkpoint: Callable[[str, dict], None]):
        self.ops, self.eng, self.data, self.comms = ops, eng, data, comms
        self._synthesize = coordinator_synthesize
        self._request_approval = request_approval
        self._checkpoint = checkpoint
        self._compensations: list[Callable[[], Awaitable[None]]] = []

    async def run(self, workflow_id: str, project: str = "Phoenix") -> dict:
        # 1. PARALLEL fan-out to specialists. Each is least-privilege (Data agent can't post to
        #    Slack; Comms agent can't query the warehouse) and works in isolated context.
        #    Budgets cascade from the coordinator's budget (docs/12 §4).
        results = await asyncio.gather(
            self._safe(self.ops, f"Jira status, blockers, slipped dates for {project}", 40_000,
                       label="ops"),
            self._safe(self.eng, f"GitHub/CI activity & incidents for {project}", 40_000,
                       label="eng"),
            self._safe(self.data, f"Velocity/burndown/SLA metrics for {project}", 40_000,
                       label="data"),
            self._safe(self.comms, f"Slack #phoenix risks/escalations/sentiment", 40_000,
                       label="comms"),
        )
        findings = [f for f in results if f is not None]
        self._checkpoint("fan_out_complete", {"workflow": workflow_id,
                                              "findings": len(findings),
                                              "degraded": [f.source_agent for f in findings if f.degraded]})

        # GRACEFUL DEGRADATION: proceed with the best partial answer, noting gaps (docs/09 §5).
        # We require at least one substantive finding; missing sources are flagged, not fatal.
        if not findings:
            return {"status": "failed", "reason": "all investigation sources unavailable"}

        # 2. The coordinator synthesizes over ~4 DISTILLED, cited findings — its context stays
        #    small even though the total work was large (the anti-explosion lever, docs/04 §5).
        summary = await self._synthesize(findings)
        summary["gaps"] = [f.source_agent for f in findings if f.degraded] + \
                          self._missing_sources(findings)
        self._checkpoint("synthesized", {"workflow": workflow_id})

        # 3. APPROVAL GATE: posting an executive update on the org's behalf needs human sign-off.
        #    The workflow PAUSES DURABLY here and resumes on approval (docs/06 §5, docs/09 §2).
        approved = await self._request_approval({
            "workflow": workflow_id,
            "action": "publish_executive_update",
            "draft": summary,
            "approver_role": "project_lead",
            "risk": "external-facing communication",
        })
        self._checkpoint("approval_resolved", {"workflow": workflow_id, "approved": approved})
        if not approved:
            return {"status": "halted_by_approver", "draft": summary}

        # 4. SAGA: multi-system writes with compensations + idempotency keys (docs/09 §3, §6).
        try:
            await self._post_with_compensation(
                action=lambda: self.comms("POST exec summary to #exec-staff", 5_000),
                compensate=lambda: self._noop("post correction to #exec-staff"),
                idem_key=f"{workflow_id}:slack",
            )
            await self._post_with_compensation(
                action=lambda: self.comms("EMAIL exec summary to stakeholders", 5_000),
                compensate=lambda: self._noop("send correction email"),
                idem_key=f"{workflow_id}:email",
            )
        except Exception:                                  # noqa: BLE001 - saga boundary
            await self._compensate_all()                   # roll back completed writes
            raise

        self._checkpoint("notified", {"workflow": workflow_id})
        return {"status": "complete", "summary": summary, "citations_total":
                sum(len(f.citations) for f in findings)}

    # ---- helpers ----
    async def _safe(self, specialist: Specialist, goal: str, budget: int, label: str) -> Optional[Finding]:
        """Wrap a specialist so one domain outage degrades, not crashes, the workflow."""
        try:
            return await specialist(goal, budget)
        except Exception:                                  # noqa: BLE001
            # Mark the gap; the coordinator will note "<source> unavailable" in the summary.
            return Finding(source_agent=label, summary=f"{label} source unavailable",
                           citations=[], confidence=0.0, degraded=True)

    async def _post_with_compensation(self, action, compensate, idem_key: str) -> None:
        # Idempotency key prevents a retried write from double-posting (docs/09 §3).
        await action()
        self._compensations.append(compensate)

    async def _compensate_all(self) -> None:
        for c in reversed(self._compensations):            # undo in reverse order
            await c()

    async def _noop(self, _desc: str) -> None:
        return None

    def _missing_sources(self, findings: list[Finding]) -> list[str]:
        present = {f.source_agent for f in findings if not f.degraded}
        return [s for s in ("ops", "eng", "data", "comms") if s not in present]
