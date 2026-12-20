"""FastAPI application and application-scoped agent runtime."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.agents.decision import DecisionAgent
from app.agents.monitoring import MonitoringAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.predictive import PredictiveAgent
from app.bus import AsyncMessageBus
from app.config import settings
from app.integrations import MockFactoryIntegrations
from app.llm.client import llm_client
from app.memory import MachineMemory
from app.rag.embedder import Embedder
from app.rag.retriever import KnowledgeRetriever
from app.schemas import Incident, IncidentState
from app.simulator.machine import MachineSimulator
from app.twin.usd_twin import UsdTwin

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("smart_factory")


class FaultRequest(BaseModel):
    machine_id: str
    fault_type: str


class DecisionRequest(BaseModel):
    approver: str = "dashboard operator"
    reason: str = "Rejected by operator"


class FactoryRuntime:
    def __init__(self) -> None:
        self.bus = AsyncMessageBus()
        self.memory = MachineMemory(settings.memory_window)
        self.simulator = MachineSimulator(self.bus, settings.tick_interval_seconds)
        self.twin = UsdTwin(Path(__file__).resolve().parent.parent / settings.twin_path,
                            list(self.simulator.machines))
        self.retriever = KnowledgeRetriever(Path(__file__).resolve().parent.parent / "knowledge_base",
                                            embedder=Embedder(settings))
        self.integrations = MockFactoryIntegrations(self.simulator)
        self.orchestrator = OrchestratorAgent(self.bus, self.integrations, self._on_incident_state)
        self.decision = DecisionAgent(self.bus, self.retriever, llm_client)
        self.predictive = PredictiveAgent(self.bus, self.memory)
        self.monitoring = MonitoringAgent(self.bus, self.memory)
        self.agents = [self.orchestrator, self.decision, self.predictive, self.monitoring]

    def _on_incident_state(self, incident: Incident) -> None:
        machine = self.simulator.machines[incident.machine_id]
        reading = self.simulator.latest_readings.get(incident.machine_id)
        if machine.stopped:
            status = "stopped"
        elif machine.speed_factor < 1:
            status = "reduced speed"
        elif incident.state == IncidentState.AWAITING_APPROVAL:
            status = "approval required"
        elif incident.state == IncidentState.REJECTED:
            status = "recommendation rejected"
        else:
            status = "running"
        self.twin.update_incident(incident, reading, status, machine.last_action)

    async def start(self) -> None:
        logger.info("LLM startup mode=%s", llm_client.startup_message())
        for agent in self.agents:
            await agent.start()
        await self.simulator.start()
        logger.info("Factory runtime started machines=%s", list(self.simulator.machines))

    async def stop(self) -> None:
        await self.simulator.stop()
        for agent in reversed(self.agents):
            await agent.stop()

    def machines(self) -> list[dict]:
        result = []
        for machine_id, machine in self.simulator.machines.items():
            reading = self.simulator.latest_readings.get(machine_id)
            result.append({
                "machine_id": machine_id,
                "status": "stopped" if machine.stopped else "running",
                "temperature": reading.temperature if reading else machine.temperature,
                "vibration": reading.vibration if reading else machine.vibration,
                "motor_current": reading.motor_current if reading else machine.motor_current,
                "rpm": reading.rpm if reading else machine.rpm * machine.speed_factor,
                "pressure": reading.pressure if reading else machine.pressure,
                "last_action": machine.last_action,
                "active_fault": machine.active_fault,
                "speed_factor": machine.speed_factor,
            })
        return result


runtime = FactoryRuntime()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await runtime.retriever.initialize()
    await runtime.start()
    try:
        yield
    finally:
        await runtime.stop()


app = FastAPI(title="Smart Factory Agentic AI", version="1.0.0", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def dashboard() -> str:
    return (Path(__file__).resolve().parent.parent / "dashboard" / "index.html").read_text(encoding="utf-8")


@app.get("/machines")
async def get_machines() -> list[dict]:
    return runtime.machines()


@app.post("/faults")
async def inject_fault(request: FaultRequest) -> dict[str, str]:
    try:
        runtime.simulator.inject_fault(request.machine_id, request.fault_type)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "injected", "machine_id": request.machine_id, "fault_type": request.fault_type}


@app.get("/incidents")
async def get_incidents() -> list[dict]:
    return [incident.model_dump(mode="json") for incident in runtime.orchestrator.incidents.values()]


@app.get("/twin")
async def get_twin() -> dict:
    return {"backend": runtime.twin.backend, "path": str(runtime.twin.path),
            "machines": runtime.twin.snapshot()}


@app.post("/incidents/{incident_id}/approve")
async def approve_incident(incident_id: str, request: DecisionRequest | None = None) -> dict:
    request = request or DecisionRequest()
    try:
        incident = await runtime.orchestrator.approve(incident_id, request.approver)
        return incident.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/incidents/{incident_id}/reject")
async def reject_incident(incident_id: str, request: DecisionRequest | None = None) -> dict:
    request = request or DecisionRequest()
    try:
        incident = await runtime.orchestrator.reject(incident_id, request.approver, request.reason)
        return incident.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/events")
async def events() -> StreamingResponse:
    queue = runtime.bus.subscribe_all()

    async def stream():
        yield "retry: 1000\n\n"
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"data: {message.model_dump_json()}\n\n"
                    queue.task_done()
                except TimeoutError:
                    yield ": keep-alive\n\n"
        except asyncio.CancelledError:
            return

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/status")
async def get_status() -> dict[str, str]:
    return {"llm_mode": llm_client.mode, "llm_startup": llm_client.startup_message(),
            "embedding_mode": runtime.retriever.embedder.mode, "twin_backend": runtime.twin.backend}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
