import json
import uuid
from datetime import datetime

from app.models import DeadLetterRecord, Notification, NotificationStatus, NotificationType, ProcessedEvent
from shared.idempotency import already_processed, mark_processed
from shared.logging import set_correlation_id

CONSUMER = "notification-service"


async def handle_notification(session_factory, payload: dict) -> None:
    event_id = payload.get("event_id")
    if payload.get("correlation_id"):
        set_correlation_id(str(payload["correlation_id"]))
    if not event_id:
        return
    message = payload.get("message") or f"{payload.get('event_type')} for {payload.get('order_id')}"
    user_id = payload.get("user_id")
    if not user_id:
        return
    if "FORCE_NOTIFY_FAIL" in message:
        raise RuntimeError("Simulated notification failure")

    async with session_factory() as db:
        if await already_processed(db, ProcessedEvent, event_id, CONSUMER):
            return
        ntype = payload.get("notification_type", "email")
        try:
            ntype_enum = NotificationType(ntype)
        except Exception:
            ntype_enum = NotificationType.EMAIL
        notification = Notification(
            user_id=uuid.UUID(user_id),
            type=ntype_enum,
            message=message,
            status=NotificationStatus.SENT,
            sent_at=datetime.utcnow(),
        )
        db.add(notification)
        await mark_processed(db, ProcessedEvent, event_id, CONSUMER)
        await db.commit()


async def handle_dlq(session_factory, payload: dict) -> None:
    event_id = payload.get("event_id") or str(uuid.uuid4())
    async with session_factory() as db:
        if await already_processed(db, ProcessedEvent, event_id, "notification-dlq"):
            return
        db.add(
            DeadLetterRecord(
                original_topic=str(payload.get("original_topic") or "unknown"),
                event_type=str(payload.get("original_event_type") or payload.get("event_type") or "unknown"),
                error_message=str(payload.get("error_message") or ""),
                payload=json.dumps(payload.get("payload") or payload, default=str),
                correlation_id=str(payload.get("correlation_id") or ""),
                retry_count=int(payload.get("retry_count") or 0),
            )
        )
        await mark_processed(db, ProcessedEvent, event_id, "notification-dlq")
        await db.commit()
