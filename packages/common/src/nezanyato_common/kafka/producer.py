from typing import Protocol

from aiokafka import AIOKafkaProducer

from nezanyato_common.kafka.events import EventEnvelope


class EventPublisher(Protocol):
    async def start(self) -> None: ...

    async def publish(self, topic: str, key: str, event: EventEnvelope) -> None: ...

    async def stop(self) -> None: ...


class KafkaEventPublisher:
    def __init__(self, *, bootstrap_servers: str, client_id: str) -> None:
        self._producer = AIOKafkaProducer(
            bootstrap_servers=bootstrap_servers,
            client_id=client_id,
            acks="all",
            enable_idempotence=True,
            compression_type="gzip",
            linger_ms=5,
        )
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        await self._producer.start()
        self._started = True

    async def publish(self, topic: str, key: str, event: EventEnvelope) -> None:
        await self._producer.send_and_wait(
            topic,
            key=key.encode("utf-8"),
            value=event.to_json(),
            headers=[
                ("event_type", event.event_type.encode("utf-8")),
                ("event_id", str(event.event_id).encode("utf-8")),
            ],
        )

    async def stop(self) -> None:
        if not self._started:
            return
        await self._producer.stop()
        self._started = False
