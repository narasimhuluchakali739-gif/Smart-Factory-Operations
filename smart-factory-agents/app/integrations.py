"""Mock connected-system interface used by the orchestration agent."""

from __future__ import annotations

from typing import Protocol

from app.simulator.machine import MachineSimulator


class FactoryIntegrations(Protocol):
    def create_maintenance_ticket(self, machine_id: str, incident_id: str, details: str) -> str: ...
    def reduce_machine_speed(self, machine_id: str) -> str: ...
    def stop_machine(self, machine_id: str) -> str: ...
    def notify_operator(self, machine_id: str, message: str) -> str: ...
    def execute_action(self, machine_id: str, incident_id: str, action: str, rationale: str) -> str: ...


class MockFactoryIntegrations:
    """Records calls locally and feeds machine-control actions into the simulator."""

    def __init__(self, simulator: MachineSimulator) -> None:
        self.simulator = simulator
        self.tickets: list[dict[str, str]] = []
        self.notifications: list[dict[str, str]] = []

    def create_maintenance_ticket(self, machine_id: str, incident_id: str, details: str) -> str:
        ticket_id = f"MT-{len(self.tickets) + 1:04d}"
        self.tickets.append({"id": ticket_id, "machine_id": machine_id,
                             "incident_id": incident_id, "details": details})
        return ticket_id

    def reduce_machine_speed(self, machine_id: str) -> str:
        self.simulator.reduce_machine_speed(machine_id)
        return "Machine speed reduced to 65%."

    def stop_machine(self, machine_id: str) -> str:
        self.simulator.stop_machine(machine_id)
        return "Machine stopped."

    def notify_operator(self, machine_id: str, message: str) -> str:
        self.notifications.append({"machine_id": machine_id, "message": message})
        return "Operator notification recorded."

    def execute_action(self, machine_id: str, incident_id: str, action: str, rationale: str) -> str:
        details = f"{rationale} Incident {incident_id}."
        ticket = self.create_maintenance_ticket(machine_id, incident_id, details)
        messages = [f"Maintenance ticket {ticket} created."]
        if action == "reduce_machine_speed":
            messages.append(self.reduce_machine_speed(machine_id))
            messages.append(self.notify_operator(machine_id, details))
        elif action == "stop_machine":
            messages.append(self.stop_machine(machine_id))
            messages.append(self.notify_operator(machine_id, details))
        elif action == "notify_operator":
            messages.append(self.notify_operator(machine_id, details))
        elif action != "schedule_inspection":
            raise ValueError(f"Unsupported factory action {action}")
        self.simulator.machines[machine_id].last_action = action
        return " ".join(messages)
