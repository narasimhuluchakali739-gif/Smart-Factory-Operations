"""Shared agent lifecycle and message helpers."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from app.bus import AsyncMessageBus
from app.schemas import BusMessage, MessageType

logger = logging.getLogger("smart_factory.agents")


class BaseAgent:
    def __init__(self, name: str, bus: AsyncMessageBus) -> None:
        self.name = name
        self.bus = bus
        self._subscriptions: list[tuple[asyncio.Queue[BusMessage], Callable[[BusMessage], Awaitable[None]]]] = []
        self._tasks: list[asyncio.Task[None]] = []
        self._running = False

    def subscribe(self, topic: str, handler: Callable[[BusMessage], Awaitable[None]]) -> None:
        self._subscriptions.append((self.bus.subscribe(topic), handler))

    async def send(
        self, topic: str, message_type: MessageType, payload: dict, correlation_id: str,
        receiver: str = "broadcast",
    ) -> BusMessage:
        message = BusMessage(sender=self.name, receiver=receiver, type=message_type, payload=payload,
                             correlation_id=correlation_id)
        logger.info("agent=%s sent type=%s correlation_id=%s", self.name, message_type, correlation_id)
        await self.bus.publish(topic, message)
        return message

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._tasks = [asyncio.create_task(self._consume(queue, handler)) for queue, handler in self._subscriptions]
        logger.info("agent=%s started subscriptions=%d", self.name, len(self._subscriptions))

    async def stop(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    async def _consume(self, queue: asyncio.Queue[BusMessage], handler: Callable[[BusMessage], Awaitable[None]]) -> None:
        while self._running:
            message = await queue.get()
            try:
                logger.info("agent=%s received type=%s from=%s correlation_id=%s", self.name, message.type,
                            message.sender, message.correlation_id)
                await handler(message)
            except Exception:
                logger.exception("agent=%s failed to handle type=%s", self.name, message.type)
            finally:
                queue.task_done()
