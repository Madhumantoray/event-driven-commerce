from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def already_processed(db: AsyncSession, model, event_id: str, consumer: str) -> bool:
    result = await db.execute(
        select(model).where(model.event_id == event_id, model.consumer == consumer)
    )
    return result.scalar_one_or_none() is not None


async def mark_processed(db: AsyncSession, model, event_id: str, consumer: str) -> None:
    db.add(model(event_id=event_id, consumer=consumer, processed_at=datetime.utcnow()))
