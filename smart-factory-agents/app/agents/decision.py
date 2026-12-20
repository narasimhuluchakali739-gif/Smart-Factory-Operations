"""Business-rule action selection enriched with RAG and optional NIM rationale."""

from __future__ import annotations

import json

from app.agents.base import BaseAgent
from app.bus import AsyncMessageBus
from app.llm.client import LLMClient, llm_client
from app.rag.retriever import KnowledgeRetriever
from app.schemas import BusMessage, MessageType, PredictionReport, Recommendation


class DecisionAgent(BaseAgent):
    def __init__(self, bus: AsyncMessageBus, retriever: KnowledgeRetriever,
                 llm: LLMClient = llm_client) -> None:
        super().__init__("decision-agent", bus)
        self.retriever = retriever
        self.llm = llm
        self.subscribe("factory.predictions", self.on_prediction)

    async def on_prediction(self, message: BusMessage) -> None:
        report = PredictionReport.model_validate(message.payload)
        action, rule_rationale = self._business_rule(report)
        query = f"{report.metric} {report.severity} {report.observed_value} trend {report.trend_per_minute} {report.recommendation}"
        contexts = await self.retriever.retrieve(query)
        sources = list(dict.fromkeys(item["source"] for item in contexts))
        context_text = "\n\n".join(item["text"] for item in contexts)
        fallback = lambda: {"rationale": rule_rationale}
        result = await self.llm.complete_json(
            "You support industrial maintenance decisions. Return a JSON object with one concise rationale field. "
            "Do not change the approved action or bypass safety procedures.",
            f"Machine: {report.machine_id}\nMetric: {report.metric}\nValue: {report.observed_value}\n"
            f"Trend per minute: {report.trend_per_minute}\nRisk: {report.failure_probability}\n"
            f"Action fixed by business rules: {action}\nRule rationale: {rule_rationale}\n"
            f"Maintenance references:\n{context_text}", fallback,
        )
        rationale = result.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            rationale = rule_rationale
        rationale = f"{rationale.strip()} Business rule action: {action}."
        requires_approval = report.severity in {"high", "critical"}
        recommendation = Recommendation(machine_id=report.machine_id, action=action, rationale=rationale,
                                        severity=report.severity, confidence=max(0.0, min(1.0, report.failure_probability)),
                                        requires_approval=requires_approval, sources=sources)
        await self.send("factory.recommendations", MessageType.RECOMMENDATION,
                        recommendation.model_dump(mode="json"), message.correlation_id)

    @staticmethod
    def _business_rule(report: PredictionReport) -> tuple[str, str]:
        if report.metric == "vibration" and report.severity in {"high", "critical"}:
            return "stop_machine", "Severe vibration can precede bearing failure. Stop the machine and create a maintenance ticket."
        if report.metric == "temperature" and report.observed_value > 90 and report.trend_per_minute > 0:
            return "reduce_machine_speed", "Temperature is above 90 C and rising. Reduce load and schedule a cooling-system inspection."
        if report.metric == "motor_current":
            return "reduce_machine_speed", "Motor current is elevated. Reduce speed, notify the operator, and inspect for excess load or drive faults."
        if report.severity == "critical":
            return "stop_machine", "Critical sensor conditions require a controlled stop and maintenance inspection."
        return "schedule_inspection", report.recommendation
