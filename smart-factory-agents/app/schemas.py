"""Typed messages and domain models shared by the agents and API."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MessageType(StrEnum):
    SENSOR_READING = "sensor_reading"
    ANOMALY = "anomaly"
    PREDICTION = "prediction"
    RECOMMENDATION = "recommendation"
    APPROVAL_REQUEST = "approval_request"
    ACTION_RESULT = "action_result"
    ALERT = "alert"


class BusMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=utc_now)
    sender: str
    receiver: str = "broadcast"
    type: MessageType
    payload: dict[str, Any]
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))


class SensorReading(BaseModel):
    machine_id: str
    timestamp: datetime = Field(default_factory=utc_now)
    temperature: float
    vibration: float
    motor_current: float
    rpm: float
    pressure: float


class Anomaly(BaseModel):
    machine_id: str
    metric: str
    value: float
    baseline: float
    severity: str
    detected_at: datetime = Field(default_factory=utc_now)
    reason: str


class PredictionReport(BaseModel):
    machine_id: str
    metric: str
    observed_value: float = 0
    severity: str
    failure_probability: float
    remaining_useful_life_hours: float
    trend_per_minute: float
    recommendation: str
    explanation: str


class Recommendation(BaseModel):
    machine_id: str
    action: str
    rationale: str
    severity: str
    confidence: float
    requires_approval: bool
    sources: list[str] = Field(default_factory=list)


class ApprovalRequest(BaseModel):
    incident_id: str
    machine_id: str
    action: str
    severity: str
    rationale: str
    requested_at: datetime = Field(default_factory=utc_now)


class ActionResult(BaseModel):
    incident_id: str
    machine_id: str
    action: str
    status: str
    detail: str
    completed_at: datetime = Field(default_factory=utc_now)


class Alert(BaseModel):
    incident_id: str
    machine_id: str
    severity: str
    status: str
    title: str
    detail: str
    created_at: datetime = Field(default_factory=utc_now)


class IncidentState(StrEnum):
    DETECTED = "DETECTED"
    ANALYSED = "ANALYSED"
    RECOMMENDED = "RECOMMENDED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTED = "EXECUTED"
    REJECTED = "REJECTED"


class Incident(BaseModel):
    id: str
    machine_id: str
    state: IncidentState = IncidentState.DETECTED
    severity: str = "low"
    metric: str = ""
    value: float = 0
    action: str = ""
    rationale: str = ""
    confidence: float = 0
    requires_approval: bool = False
    sources: list[str] = Field(default_factory=list)
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    result: ActionResult | None = None

