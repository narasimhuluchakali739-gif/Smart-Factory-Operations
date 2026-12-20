import asyncio

from app.agents.monitoring import MonitoringAgent
from app.agents.predictive import PredictiveAgent
from app.bus import AsyncMessageBus
from app.memory import MachineMemory
from app.schemas import BusMessage, MessageType, SensorReading


def test_monitoring_agent_detects_threshold_anomaly():
    async def scenario():
        bus = AsyncMessageBus()
        memory = MachineMemory()
        agent = MonitoringAgent(bus, memory, cooldown_seconds=0)
        output = bus.subscribe("factory.anomalies")
        reading = SensorReading(machine_id="CNC-01", temperature=101, vibration=0.4,
                                motor_current=22, rpm=1800, pressure=6.2)
        incoming = BusMessage(sender="simulator", type=MessageType.SENSOR_READING,
                              payload=reading.model_dump(mode="json"), correlation_id="incident-hot")
        await agent.on_reading(incoming)
        anomaly = await output.get()
        assert anomaly.type == MessageType.ANOMALY
        assert anomaly.payload["metric"] == "temperature"
        assert anomaly.payload["severity"] == "critical"
        assert anomaly.correlation_id == "incident-hot"

    asyncio.run(scenario())


def test_predictive_agent_estimates_risk_and_trend():
    async def scenario():
        bus = AsyncMessageBus()
        memory = MachineMemory()
        for second in range(20):
            memory.add_reading(SensorReading(machine_id="CNC-01", temperature=70 + second * 0.7,
                                             vibration=0.4, motor_current=22, rpm=1800, pressure=6.2))
        agent = PredictiveAgent(bus, memory)
        output = bus.subscribe("factory.predictions")
        incoming = BusMessage(sender="monitor", type=MessageType.ANOMALY,
                              payload={"machine_id": "CNC-01", "metric": "temperature", "value": 86.0,
                                       "baseline": 76.0, "severity": "high", "reason": "rising"},
                              correlation_id="incident-hot")
        await agent.on_anomaly(incoming)
        report = await output.get()
        assert report.type == MessageType.PREDICTION
        assert report.payload["trend_per_minute"] > 0
        assert 0 < report.payload["failure_probability"] <= 1
        assert report.payload["remaining_useful_life_hours"] >= 0
        assert "linear" in report.payload["explanation"]

    asyncio.run(scenario())
