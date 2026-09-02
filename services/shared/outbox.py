import asyncio
import json
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from shared.events import TOPICS
from shared.kafka import publish_event

logger = logging.getLogger("outbox")

EVENT_TOPIC_MAP = {
    "OrderCreated": TOPICS["orders"],
    "OrderCancelled": TOPICS["orders"],
    "OrderConfirmed": TOPICS["orders"],
    "NotificationRequested": TOPICS["notifications"],
    "PaymentSucceeded": TOPICS["payments"],
    "PaymentFailed": TOPICS["payments"],
    "PaymentTimedOut": TOPICS["payments"],
    "InventoryReserved": TOPICS["inventory"],
    "InventoryReservationFailed": TOPICS["inventory"],
    "InventoryReleased": TOPICS["inventory"],
}


async def publish_pending_outbox(
    session_factory: async_sessionmaker[AsyncSession],
    outbox_model,
    producer,
) -> int:
    published = 0
    async with session_factory() as session:
        result = await session.execute(
            select(outbox_model)
            .where(outbox_model.published_at.is_(None))
            .order_by(outbox_model.created_at)
            .limit(50)
        )
        rows = result.scalars().all()
        for row in rows:
            payload = json.loads(row.payload)
            topic = EVENT_TOPIC_MAP.get(row.event_type, TOPICS["orders"])
            key = str(payload.get("order_id") or row.aggregate_id)
            await publish_event(producer, topic, payload, key=key)
            row.published_at = datetime.utcnow()
            published += 1
        if rows:
            await session.commit()
    return published


async def run_outbox_loop(
    session_factory: async_sessionmaker[AsyncSession],
    outbox_model,
    producer,
    interval_seconds: float = 1.0,
) -> None:
    while True:
        try:
            await publish_pending_outbox(session_factory, outbox_model, producer)
        except Exception as exc:
            logger.warning("outbox publish failed: %s", exc)
        await asyncio.sleep(interval_seconds)
