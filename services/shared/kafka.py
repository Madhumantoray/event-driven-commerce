import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError

from shared.events import DeadLetterEvent, TOPICS
from shared.logging import get_correlation_id, set_correlation_id

logger = logging.getLogger("kafka")

ALL_TOPICS = list(TOPICS.values())


async def create_topics(bootstrap_servers: str, topics: list[str] | None = None) -> None:
    topics = topics or ALL_TOPICS
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers)
    try:
        await admin.start()
        new_topics = [NewTopic(name=t, num_partitions=1, replication_factor=1) for t in topics]
        try:
            await admin.create_topics(new_topics)
        except TopicAlreadyExistsError:
            pass
        except Exception as exc:
            if "already exists" not in str(exc).lower():
                logger.warning("topic create: %s", exc)
    finally:
        await admin.close()


async def wait_for_kafka(bootstrap_servers: str, attempts: int = 30) -> None:
    last_error = None
    for _ in range(attempts):
        try:
            await create_topics(bootstrap_servers)
            return
        except Exception as exc:
            last_error = exc
            await asyncio.sleep(2)
    raise RuntimeError(f"Kafka not ready: {last_error}")


async def create_producer(bootstrap_servers: str) -> AIOKafkaProducer:
    producer = AIOKafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
    )
    await producer.start()
    return producer


async def publish_event(producer: AIOKafkaProducer, topic: str, event: dict[str, Any], key: str | None = None) -> None:
    await producer.send_and_wait(topic, event, key=key)


Handler = Callable[[dict[str, Any]], Awaitable[None]]


async def send_to_dlq(
    producer: AIOKafkaProducer | None,
    original_topic: str,
    payload: dict[str, Any],
    error: str,
    retry_count: int,
) -> None:
    event = DeadLetterEvent(
        original_topic=original_topic,
        original_event_type=str(payload.get("event_type", "unknown")),
        error_message=error,
        retry_count=retry_count,
        payload=payload,
        correlation_id=str(payload.get("correlation_id") or get_correlation_id()),
    )
    if producer is None:
        logger.error("DLQ producer missing: %s", event.model_dump())
        return
    await publish_event(producer, TOPICS["dlq"], event.model_dump(), key=str(payload.get("order_id") or payload.get("event_id")))


async def consume_loop(
    bootstrap_servers: str,
    topic: str,
    group_id: str,
    handler: Handler,
    producer: AIOKafkaProducer | None = None,
    max_retries: int = 3,
) -> None:
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )
    await consumer.start()
    logger.info("consuming %s as %s", topic, group_id)
    try:
        async for msg in consumer:
            payload = msg.value if isinstance(msg.value, dict) else {}
            set_correlation_id(str(payload.get("correlation_id") or ""))
            last_error = None
            for attempt in range(1, max_retries + 1):
                try:
                    await handler(payload)
                    last_error = None
                    break
                except Exception as exc:
                    last_error = exc
                    logger.warning("handler failed attempt %s/%s: %s", attempt, max_retries, exc)
                    await asyncio.sleep(0.4 * attempt)
            if last_error is not None:
                await send_to_dlq(producer, topic, payload, str(last_error), max_retries)
            await consumer.commit()
    finally:
        await consumer.stop()
