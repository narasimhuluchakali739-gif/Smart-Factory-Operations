import asyncio

from app.agents.base import BaseAgent
from app.bus import AsyncMessageBus
from app.schemas import MessageType


class EchoAgent(BaseAgent):
    def __init__(self, name, bus, topic, received):
        super().__init__(name, bus)
        self.received = received
        self.subscribe(topic, self.handle)

    async def handle(self, message):
        self.received.append(message.payload["value"])


def test_two_agents_exchange_a_typed_message():
    async def scenario():
        bus = AsyncMessageBus()
        received = []
        sender = BaseAgent("sender", bus)
        receiver = EchoAgent("receiver", bus, "demo", received)
        await receiver.start()
        await sender.send("demo", MessageType.ALERT, {"value": "ready"}, "incident-1")
        await asyncio.sleep(0.02)
        await receiver.stop()
        assert received == ["ready"]
        assert bus.history[-1].correlation_id == "incident-1"

    asyncio.run(scenario())
