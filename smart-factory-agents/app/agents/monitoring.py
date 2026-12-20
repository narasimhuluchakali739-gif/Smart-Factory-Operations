"""Threshold and rolling z-score anomaly detector."""

from __future__ import annotations

from datetime import datetime, timezone
from statistics import fmean

from app.agents.base import BaseAgent
from app.bus import AsyncMessageBus
from app.config import settings
from app.memory import MachineMemory
from app.schemas import Anomaly, BusMessage, MessageType, SensorReading


class MonitoringAgent(BaseAgent):
    METRICS = ("temperature", "vibration", "motor_current", "rpm", "pressure")
    THRESHOLDS = {
        "temperature": ((95, "critical"), (88, "high"), (80, "medium"), (75, "low")),
        "vibration": ((2.5, "critical"), (1.5, "high"), (0.9, "medium"), (0.7, "low")),
        "motor_current": ((48, "critical"), (38, "high"), (32, "medium"), (28, "low")),
        "pressure": ((10, "critical"), (9, "high"), (8.5, "medium"), (8, "low")),
    }

    def __init__(self, bus: AsyncMessageBus, memory: MachineMemory, cooldown_seconds: float | None = None) -> None:
        super().__init__("monitoring-agent", bus)
        self.memory = memory
        self.cooldown_seconds = settings.anomaly_cooldown_seconds if cooldown_seconds is None else cooldown_seconds
        self.cooldowns: dict[tuple[str, str], datetime] = {}
        self.subscribe("sensor.readings", self.on_reading)

    async def on_reading(self, message: BusMessage) -> None:
        reading = SensorReading.model_validate(message.payload)
        self.memory.add_reading(reading)
        for metric in self.METRICS:
            value = float(getattr(reading, metric))
            threshold = self._threshold_severity(metric, value)
            z_score = self._rolling_z_score(reading.machine_id, metric, value)
            if threshold is None and (z_score is None or abs(z_score) < 4.0):
                continue
            severity = threshold or "medium"
            if z_score is not None and abs(z_score) >= 6.0 and severity in {"low", "medium"}:
                severity = "high"
            cooldown_key = (reading.machine_id, metric)
            now = datetime.now(timezone.utc)
            previous = self.cooldowns.get(cooldown_key)
            if previous and (now - previous).total_seconds() < self.cooldown_seconds:
                continue
            self.cooldowns[cooldown_key] = now
            baseline = self._baseline(metric, reading.machine_id)
            anomaly = Anomaly(machine_id=reading.machine_id, metric=metric, value=value,
                              baseline=baseline, severity=severity,
                              reason=f"{metric} outside expected range" + (f" (z={z_score:.1f})" if z_score is not None else ""))
            self.memory.add_event(reading.machine_id, {"kind": "anomaly", **anomaly.model_dump(mode="json")})
            await self.send("factory.anomalies", MessageType.ANOMALY, anomaly.model_dump(mode="json"),
                            message.correlation_id)

    def _threshold_severity(self, metric: str, value: float) -> str | None:
        for limit, severity in self.THRESHOLDS.get(metric, ()):
            if value >= limit:
                return severity
        return None

    def _rolling_z_score(self, machine_id: str, metric: str, value: float) -> float | None:
        values = [float(getattr(r, metric)) for r in self.memory.recent_readings(machine_id, 30)][:-1]
        if len(values) < 8:
            return None
        mean = sum(values) / len(values)
        variance = sum((item - mean) ** 2 for item in values) / len(values)
        if variance < 1e-9:
            return None
        return (value - mean) / variance**0.5

    def _baseline(self, metric: str, machine_id: str) -> float:
        defaults = {
            "CNC-01": {"temperature": 68.0, "vibration": 0.38, "motor_current": 22.0, "rpm": 1800.0, "pressure": 6.2},
            "ROBOT-ARM-02": {"temperature": 61.0, "vibration": 0.32, "motor_current": 17.0, "rpm": 1450.0, "pressure": 5.8},
            "CONVEYOR-03": {"temperature": 54.0, "vibration": 0.28, "motor_current": 12.0, "rpm": 900.0, "pressure": 4.9},
        }
        values = [float(getattr(r, metric)) for r in self.memory.recent_readings(machine_id, 30)][:-1]
        return fmean(values) if values else defaults.get(machine_id, {}).get(metric, 0.0)
