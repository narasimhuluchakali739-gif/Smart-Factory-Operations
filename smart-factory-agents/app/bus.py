"""Small topic-based asyncio publish/subscribe bus with an event history."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from typing import DefaultDict

from app.schemas import BusMessage


class AsyncMessageBus:
    def __init__(self, history_size: int = 1000) -> None:
        self._subscribers: DefaultDict[str, list[asyncio.Queue[BusMessage]]] = defaultdict(list)
        self._event_subscribers: list[asyncio.Queue[BusMessage]] = []
        self.history: deque[BusMessage] = deque(maxlen=history_size)
        self._history_changed = asyncio.Condition()

    def subscribe(self, topic: str, maxsize: int = 0) -> asyncio.Queue[BusMessage]:
        queue: asyncio.Queue[BusMessage] = asyncio.Queue(maxsize=maxsize)
        self._subscribers[topic].append(queue)
        return queue

    def subscribe_all(self, maxsize: int = 0) -> asyncio.Queue[BusMessage]:
        queue: asyncio.Queue[BusMessage] = asyncio.Queue(maxsize=maxsize)
        self._event_subscribers.append(queue)
        return queue

    async def publish(self, topic: str, message: BusMessage) -> None:
        self.history.append(message)
        for queue in tuple(self._subscribers.get(topic, [])):
            await queue.put(message)
        for queue in tuple(self._event_subscribers):
            await queue.put(message)
        async with self._history_changed:
            self._history_changed.notify_all()

    async def wait_for_event(self, after_index: int, timeout: float = 15.0) -> list[BusMessage]:
        async def wait() -> None:
            async with self._history_changed:
                await self._history_changed.wait_for(lambda: len(self.history) > after_index)

        try:
            await asyncio.wait_for(wait(), timeout)
        except TimeoutError:
            pass
        return list(self.history)[after_index:]
