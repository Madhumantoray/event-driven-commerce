import asyncio
import uuid
from datetime import datetime

from sqlalchemy import select

from app.config import settings
from app.models import OutboxEvent, Payment, PaymentStatus, ProcessedEvent
from shared.events import (
    NotificationRequestedEvent,
    PaymentFailedEvent,
    PaymentSucceededEvent,
    PaymentTimedOutEvent,
)
from shared.idempotency import already_processed, mark_processed
from shared.logging import set_correlation_id

CONSUMER = "payment-service"


def _enqueue(db, event) -> None:
    db.add(
        OutboxEvent(
            aggregate_type="payment",
            aggregate_id=str(getattr(event, "payment_id", getattr(event, "order_id", ""))),
            event_type=event.event_type,
            payload=event.model_dump_json(),
        )
    )


def _outcome(token: str) -> str:
    token = (token or "tok_ok").lower()
    if "fail" in token:
        return "failed"
    if "timeout" in token:
        return "timeout"
    return "succeeded"


async def handle_order_created(session_factory, payload: dict) -> None:
    if payload.get("event_type") != "OrderCreated":
        return
    event_id = payload.get("event_id")
    order_id = payload.get("order_id")
    cid = str(payload.get("correlation_id") or "")
    if cid:
        set_correlation_id(cid)
    if not event_id or not order_id:
        return

    payment_method = payload.get("payment_method") or {}
    token = payment_method.get("payment_token", "tok_ok")
    amount = float(payload.get("total_amount") or 0)

    async with session_factory() as db:
        if await already_processed(db, ProcessedEvent, event_id, CONSUMER):
            return
        existing = await db.execute(select(Payment).where(Payment.idempotency_key == event_id))
        payment = existing.scalar_one_or_none()
        if payment is None:
            payment = Payment(
                order_id=uuid.UUID(order_id),
                amount=amount,
                idempotency_key=event_id,
                status=PaymentStatus.PENDING,
                provider_ref=f"sim_{uuid.uuid4().hex[:10]}",
            )
            db.add(payment)
            await db.flush()

        outcome = _outcome(token)
        if outcome == "timeout":
            await asyncio.sleep(settings.PAYMENT_TIMEOUT_SECONDS)
            payment.status = PaymentStatus.TIMED_OUT
            event = PaymentTimedOutEvent(
                order_id=order_id,
                payment_id=str(payment.id),
                correlation_id=cid,
            )
        elif outcome == "failed":
            payment.status = PaymentStatus.FAILED
            event = PaymentFailedEvent(
                order_id=order_id,
                payment_id=str(payment.id),
                reason="Simulated payment failure",
                correlation_id=cid,
            )
        else:
            payment.status = PaymentStatus.SUCCEEDED
            event = PaymentSucceededEvent(
                order_id=order_id,
                payment_id=str(payment.id),
                amount=amount,
                correlation_id=cid,
            )
        payment.updated_at = datetime.utcnow()
        _enqueue(db, event)
        _enqueue(
            db,
            NotificationRequestedEvent(
                user_id=str(payload.get("user_id") or ""),
                message=f"Payment {outcome} for order {order_id}",
                correlation_id=cid,
            ),
        )
        await mark_processed(db, ProcessedEvent, event_id, CONSUMER)
        await db.commit()
