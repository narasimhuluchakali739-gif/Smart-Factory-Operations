import asyncio

from app.agents.decision import DecisionAgent
from app.agents.monitoring import MonitoringAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.predictive import PredictiveAgent
from app.bus import AsyncMessageBus
from app.integrations import MockFactoryIntegrations
from app.llm.client import LLMClient
from app.memory import MachineMemory
from app.rag.embedder import Embedder
from app.rag.retriever import KnowledgeRetriever
from app.schemas import IncidentState
from app.simulator.machine import MachineSimulator
from app.config import Settings


def test_fault_to_human_approval_to_action_and_alert():
    async def scenario():
        config = Settings(_env_file=None, nvidia_api_key=None)
        bus = AsyncMessageBus()
        memory = MachineMemory(max_events=50)
        simulator = MachineSimulator(bus, seed=2)
        retriever = KnowledgeRetriever(knowledge_dir="knowledge_base", embedder=Embedder(config))
        await retriever.initialize()
        orchestrator = OrchestratorAgent(bus, MockFactoryIntegrations(simulator))
        decision = DecisionAgent(bus, retriever, LLMClient(config))
        predictive = PredictiveAgent(bus, memory)
        monitoring = MonitoringAgent(bus, memory, cooldown_seconds=0)
        alerts = bus.subscribe("factory.alerts")

        for agent in (orchestrator, decision, predictive, monitoring):
            await agent.start()
        simulator.inject_fault("CONVEYOR-03", "overcurrent")
        await simulator.step()

        for _ in range(100):
            pending = [item for item in orchestrator.incidents.values()
                       if item.state == IncidentState.AWAITING_APPROVAL]
            if pending:
                break
            await asyncio.sleep(0.05)
        assert pending, "overcurrent incident should wait for human approval"
        incident = pending[0]
        approval_alert = await asyncio.wait_for(alerts.get(), timeout=2)
        assert approval_alert.payload["status"] == "awaiting_approval"

        await orchestrator.approve(incident.id, approver="test operator")
        assert incident.state == IncidentState.EXECUTED
        assert incident.result is not None and incident.result.status == "success"
        assert simulator.machines[incident.machine_id].speed_factor < 1
        assert orchestrator.audit_log[-1]["state"] == "EXECUTED"
        execution_alert = await asyncio.wait_for(alerts.get(), timeout=2)
        assert execution_alert.payload["status"] == "executed"
        assert orchestrator.integrations.tickets

        for agent in (monitoring, predictive, decision, orchestrator):
            await agent.stop()

    asyncio.run(scenario())
