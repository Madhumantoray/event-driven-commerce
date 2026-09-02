from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db, require_admin
from app.models import DeadLetterRecord, Notification
from shared.jwt_auth import TokenUser

router = APIRouter(tags=["Notifications"])


@router.get("/notifications")
async def list_notifications(
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    query = select(Notification).order_by(Notification.created_at.desc()).limit(100)
    if user.role != "admin":
        query = query.where(Notification.user_id == user.user_id)
    result = await db.execute(query)
    rows = result.scalars().all()
    return [
        {
            "id": str(row.id),
            "user_id": str(row.user_id),
            "type": row.type.value if hasattr(row.type, "value") else str(row.type),
            "message": row.message,
            "status": row.status.value if hasattr(row.status, "value") else str(row.status),
            "created_at": row.created_at,
            "sent_at": row.sent_at,
        }
        for row in rows
    ]


@router.get("/admin/dlq")
async def list_dlq(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    result = await db.execute(
        select(DeadLetterRecord).order_by(DeadLetterRecord.failed_at.desc()).limit(limit)
    )
    rows = result.scalars().all()
    return [
        {
            "dlq_id": str(row.id),
            "original_topic": row.original_topic,
            "event_type": row.event_type,
            "error_message": row.error_message,
            "failed_at": row.failed_at,
            "retry_count": row.retry_count,
            "correlation_id": row.correlation_id,
            "payload": row.payload,
        }
        for row in rows
    ]
