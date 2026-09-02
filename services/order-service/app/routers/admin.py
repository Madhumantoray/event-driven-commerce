from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, require_admin
from app.models import OutboxEvent

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/events")
async def list_events(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    result = await db.execute(
        select(OutboxEvent).order_by(OutboxEvent.created_at.desc()).limit(limit)
    )
    rows = result.scalars().all()
    return [
        {
            "event_id": str(row.id),
            "topic": "orders",
            "event_type": row.event_type,
            "aggregate_id": row.aggregate_id,
            "timestamp": row.created_at,
            "status": "PUBLISHED" if row.published_at else "PENDING",
        }
        for row in rows
    ]
