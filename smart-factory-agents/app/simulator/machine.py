"""Deterministic-enough machine simulator with sensor noise and injectable faults."""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass, field

from app.bus import AsyncMessageBus
from app.schemas import MessageType, SensorReading
from app.agents.base import BaseAgent


@dataclass
class SimulatedMachine:
    machine_id: str
    temperature: float
    vibration: float
    motor_current: float
    rpm: float
    pressure: float
    speed_factor: float = 1.0
    stopped: bool = False
    active_fault: str | None = None
    fault_ticks: int = 0
    last_action: str = "none"


class MachineSimulator(BaseAgent):
    """Publishes one reading per machine per tick on ``sensor.readings``."""

    BASELINES = {
        "CNC-01": (68.0, 0.38, 22.0, 1800.0, 6.2),
        "ROBOT-ARM-02": (61.0, 0.32, 17.0, 1450.0, 5.8),
        "CONVEYOR-03": (54.0, 0.28, 12.0, 900.0, 4.9),
    }

    def __init__(self, bus: AsyncMessageBus, interval_seconds: float = 1.0, seed: int = 7) -> None:
        super().__init__("machine-simulator", bus)
        self.interval_seconds = interval_seconds
        self.random = random.Random(seed)
        self.machines = {
            machine_id: SimulatedMachine(machine_id, *values)
            for machine_id, values in self.BASELINES.items()
        }
        self.latest_readings: dict[str, SensorReading] = {}
        self._task: asyncio.Task[None] | None = None

    def inject_fault(self, machine_id: str, fault_type: str) -> None:
        if machine_id not in self.machines:
            raise KeyError(f"Unknown machine {machine_id}")
        if fault_type not in {"overheating", "bearing_wear", "overcurrent"}:
            raise ValueError(f"Unsupported fault type {fault_type}")
        machine = self.machines[machine_id]
        machine.active_fault = fault_type
        machine.fault_ticks = 0

    def reduce_machine_speed(self, machine_id: str, factor: float = 0.65) -> None:
        machine = self.machines[machine_id]
        machine.speed_factor = min(machine.speed_factor, max(0.2, factor))
        machine.stopped = False
        machine.last_action = f"speed reduced to {machine.speed_factor:.0%}"

    def stop_machine(self, machine_id: str) -> None:
        machine = self.machines[machine_id]
        machine.stopped = True
        machine.speed_factor = 0.0
        machine.last_action = "machine stopped"

    def resume_machine(self, machine_id: str) -> None:
        machine = self.machines[machine_id]
        machine.stopped = False
        machine.speed_factor = 1.0
        machine.last_action = "machine resumed"

    async def step(self) -> list[SensorReading]:
        readings: list[SensorReading] = []
        for machine in self.machines.values():
            machine.fault_ticks += int(machine.active_fault is not None)
            noise = self.random.uniform
            temperature = machine.temperature + noise(-1.2, 1.2)
            vibration = max(0.02, machine.vibration + noise(-0.04, 0.04))
            current = machine.motor_current + noise(-0.9, 0.9)
            rpm = machine.rpm * machine.speed_factor + noise(-12.0, 12.0)
            pressure = machine.pressure + noise(-0.12, 0.12)

            if machine.active_fault == "overheating":
                temperature += min(42.0, 4.5 * machine.fault_ticks)
            elif machine.active_fault == "bearing_wear":
                vibration += min(6.0, 0.24 * machine.fault_ticks)
            elif machine.active_fault == "overcurrent":
                current += 32.0

            if machine.stopped:
                rpm = 0.0
                current = max(0.2, current * 0.03)
            elif machine.speed_factor < 1:
                temperature -= (1.0 - machine.speed_factor) * 4.0
                current *= machine.speed_factor

            reading = SensorReading(machine_id=machine.machine_id, temperature=temperature,
                                    vibration=vibration, motor_current=current, rpm=max(0, rpm),
                                    pressure=pressure)
            readings.append(reading)
            self.latest_readings[machine.machine_id] = reading
            message = await self.send("sensor.readings", MessageType.SENSOR_READING,
                                      reading.model_dump(mode="json"), reading.machine_id + ":" + str(reading.timestamp.timestamp()))
            # Keep the generated envelope correlation ID on the reading event.
            del message
        return readings

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def _run(self) -> None:
        while self._running:
            await self.step()
            await asyncio.sleep(self.interval_seconds)
