"""Incident state machine, human approval gate, audit log, and action execution."""

from __future__ import annotations

import asyncio
import inspect
from datetime import datetime, timezone
from typing import Any, Callable

from app.agents.base import BaseAgent
from app.bus import AsyncMessageBus
from app.integrations import FactoryIntegrations
from app.schemas import (ActionResult, Alert, ApprovalRequest, BusMessage, Incident, IncidentState,
                        MessageType, Recommendation)


class OrchestratorAgent(BaseAgent):
    def __init__(self, bus: AsyncMessageBus, integrations: FactoryIntegrations,
                 state_callback: Callable[[Incident], Any] | None = None) -> None:
        super().__init__("orchestrator-agent", bus)
        self.integrations = integrations
        self.state_callback = state_callback
        self.incidents: dict[str, Incident] = {}
        self.audit_log: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()
        self.subscribe("factory.recommendations", self.on_recommendation)

    async def on_recommendation(self, message: BusMessage) -> None:
        recommendation = Recommendation.model_validate(message.payload)
        incident_id = message.correlation_id
        async with self._lock:
            if incident_id in self.incidents:
                return
            incident = Incident(id=incident_id, machine_id=recommendation.machine_id,
                                state=IncidentState.DETECTED, severity=recommendation.severity,
                                action=recommendation.action, rationale=recommendation.rationale,
                                confidence=recommendation.confidence, requires_approval=recommendation.requires_approval,
                                sources=recommendation.sources,
                                timeline=[self._timeline(IncidentState.DETECTED, "Sensor anomaly detected"),
                                          self._timeline(IncidentState.ANALYSED, "Predictive analysis complete"),
                                          self._timeline(IncidentState.RECOMMENDED, recommendation.action)])
            self.incidents[incident_id] = incident
            self._audit(incident_id, IncidentState.RECOMMENDED, recommendation.action)
            await self._changed(incident)
            if recommendation.requires_approval:
                incident.state = IncidentState.AWAITING_APPROVAL
                incident.timeline.append(self._timeline(IncidentState.AWAITING_APPROVAL, "Human approval required"))
                self._audit(incident_id, IncidentState.AWAITING_APPROVAL, "approval requested")
                await self._changed(incident)
                request = ApprovalRequest(incident_id=incident_id, machine_id=incident.machine_id,
                                          action=incident.action, severity=incident.severity,
                                          rationale=incident.rationale)
                await self.send("factory.approvals", MessageType.APPROVAL_REQUEST,
                                request.model_dump(mode="json"), incident_id)
                await self._publish_alert(incident, "awaiting_approval", "Approval required", incident.rationale)
            else:
                await self._execute(incident)

    async def approve(self, incident_id: str, approver: str = "human operator") -> Incident:
        async with self._lock:
            incident = self._get_pending(incident_id)
            incident.timeline.append(self._timeline(IncidentState.AWAITING_APPROVAL, f"Approved by {approver}"))
            self._audit(incident_id, IncidentState.AWAITING_APPROVAL, f"approved by {approver}")
            await self._execute(incident)
            return incident

    async def reject(self, incident_id: str, approver: str = "human operator", reason: str = "Rejected by operator") -> Incident:
        async with self._lock:
            incident = self._get_pending(incident_id)
            incident.state = IncidentState.REJECTED
            incident.timeline.append(self._timeline(IncidentState.REJECTED, f"{reason} ({approver})"))
            self._audit(incident_id, IncidentState.REJECTED, f"{reason} ({approver})")
            await self._changed(incident)
            await self._publish_alert(incident, "rejected", "Recommendation rejected", reason)
            return incident

    def _get_pending(self, incident_id: str) -> Incident:
        incident = self.incidents.get(incident_id)
        if incident is None:
            raise KeyError(f"Unknown incident {incident_id}")
        if incident.state != IncidentState.AWAITING_APPROVAL:
            raise ValueError(f"Incident {incident_id} is not awaiting approval")
        return incident

    async def _execute(self, incident: Incident) -> None:
        detail = self.integrations.execute_action(incident.machine_id, incident.id, incident.action, incident.rationale)
        result = ActionResult(incident_id=incident.id, machine_id=incident.machine_id,
                             action=incident.action, status="success", detail=detail)
        incident.result = result
        incident.state = IncidentState.EXECUTED
        incident.timeline.append(self._timeline(IncidentState.EXECUTED, detail))
        self._audit(incident.id, IncidentState.EXECUTED, detail)
        await self._changed(incident)
        await self.send("factory.actions", MessageType.ACTION_RESULT, result.model_dump(mode="json"), incident.id)
        await self._publish_alert(incident, "executed", "Action executed", detail)

    async def _publish_alert(self, incident: Incident, status: str, title: str, detail: str) -> None:
        alert = Alert(incident_id=incident.id, machine_id=incident.machine_id,
                      severity=incident.severity, status=status, title=title, detail=detail)
        await self.send("factory.alerts", MessageType.ALERT, alert.model_dump(mode="json"), incident.id)

    async def _changed(self, incident: Incident) -> None:
        if self.state_callback:
            result = self.state_callback(incident)
            if inspect.isawaitable(result):
                await result

    def _audit(self, incident_id: str, state: IncidentState, detail: str) -> None:
        self.audit_log.append({"timestamp": datetime.now(timezone.utc).isoformat(),
                               "incident_id": incident_id, "state": state.value, "detail": detail})

    @staticmethod
    def _timeline(state: IncidentState, detail: str) -> dict[str, str]:
        return {"timestamp": datetime.now(timezone.utc).isoformat(), "state": state.value, "detail": detail}
