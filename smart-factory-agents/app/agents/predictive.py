"""Trend-based failure risk and remaining-useful-life estimation."""

from __future__ import annotations

import math

from app.agents.base import BaseAgent
from app.bus import AsyncMessageBus
from app.memory import MachineMemory
from app.schemas import Anomaly, BusMessage, MessageType, PredictionReport


class PredictiveAgent(BaseAgent):
    LIMITS = {"temperature": 105.0, "vibration": 3.0, "motor_current": 50.0, "pressure": 10.0}

    def __init__(self, bus: AsyncMessageBus, memory: MachineMemory) -> None:
        super().__init__("predictive-agent", bus)
        self.memory = memory
        self.subscribe("factory.anomalies", self.on_anomaly)

    async def on_anomaly(self, message: BusMessage) -> None:
        anomaly = Anomaly.model_validate(message.payload)
        values = [float(getattr(r, anomaly.metric)) for r in self.memory.recent_readings(anomaly.machine_id, 30)]
        slope_per_minute = self._linear_slope_per_minute(values)
        limit = self.LIMITS.get(anomaly.metric, anomaly.value * 1.5)
        if slope_per_minute > 0:
            remaining_hours = max(0.0, (limit - anomaly.value) / slope_per_minute / 60.0)
        else:
            remaining_hours = 999.0
        threshold_pressure = max(0.0, min(1.0, anomaly.value / limit))
        severity_factor = {"low": 0.25, "medium": 0.45, "high": 0.72, "critical": 0.95}.get(anomaly.severity, 0.3)
        trend_factor = min(1.0, max(0.0, slope_per_minute / max(limit * 0.02, 0.01)))
        probability = min(0.99, max(0.05, 0.55 * threshold_pressure + 0.25 * severity_factor + 0.20 * trend_factor))
        recommendation = self._maintenance_recommendation(anomaly)
        explanation = (f"{anomaly.metric} is {anomaly.value:.2f} with a trend of "
                       f"{slope_per_minute:.3f} units/min. This estimate extrapolates recent readings linearly.")
        report = PredictionReport(machine_id=anomaly.machine_id, metric=anomaly.metric,
                                  observed_value=anomaly.value,
                                  severity=anomaly.severity, failure_probability=round(probability, 3),
                                  remaining_useful_life_hours=round(remaining_hours, 2),
                                  trend_per_minute=round(slope_per_minute, 4),
                                  recommendation=recommendation, explanation=explanation)
        self.memory.add_event(anomaly.machine_id, {"kind": "prediction", **report.model_dump(mode="json")})
        await self.send("factory.predictions", MessageType.PREDICTION, report.model_dump(mode="json"),
                        message.correlation_id)

    @staticmethod
    def _linear_slope_per_minute(values: list[float]) -> float:
        """Least-squares slope, assuming each sample is one second apart."""
        if len(values) < 2:
            return 0.0
        n = len(values)
        mean_x = (n - 1) / 2
        mean_y = sum(values) / n
        denominator = sum((i - mean_x) ** 2 for i in range(n))
        slope_per_second = sum((i - mean_x) * (v - mean_y) for i, v in enumerate(values)) / denominator
        return slope_per_second * 60.0

    @staticmethod
    def _maintenance_recommendation(anomaly: Anomaly) -> str:
        actions = {
            "temperature": "Reduce thermal load and inspect cooling flow.",
            "vibration": "Inspect bearing lubrication and schedule a vibration analysis.",
            "motor_current": "Reduce speed and inspect the motor drive and load.",
            "pressure": "Check the pneumatic circuit and pressure regulator.",
        }
        return actions.get(anomaly.metric, "Schedule a maintenance inspection.")
