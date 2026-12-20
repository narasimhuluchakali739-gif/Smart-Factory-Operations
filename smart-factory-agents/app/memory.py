"""Short-term rolling sensor and incident context, partitioned by machine."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from app.schemas import SensorReading


class MachineMemory:
    def __init__(self, max_events: int = 50) -> None:
        self.max_events = max_events
        self._readings: dict[str, deque[SensorReading]] = defaultdict(lambda: deque(maxlen=max_events))
        self._events: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=max_events))

    def add_reading(self, reading: SensorReading) -> None:
        self._readings[reading.machine_id].append(reading)

    def add_event(self, machine_id: str, event: dict[str, Any]) -> None:
        self._events[machine_id].append(event)

    def recent_readings(self, machine_id: str, count: int | None = None) -> list[SensorReading]:
        readings = list(self._readings[machine_id])
        return readings[-count:] if count is not None else readings

    def recent_events(self, machine_id: str) -> list[dict[str, Any]]:
        return list(self._events[machine_id])
