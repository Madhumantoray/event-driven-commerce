from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Order, OrderStatus, ProcessedEvent
from app.services.order_service import cancel_order, maybe_confirm
from shared.idempotency import already_processed, mark_processed
from shared.logging import set_correlation_id

CONSUMER = "order-service"


async def handle_downstream_event(session_factory, payload: dict) -> None:
    event_id = payload.get("event_id")
    event_type = payload.get("event_type")
    order_id = payload.get("order_id")
    if payload.get("correlation_id"):
        set_correlation_id(str(payload["correlation_id"]))
    if not event_id or not order_id:
        return

    async with session_factory() as db:
        if await already_processed(db, ProcessedEvent, event_id, CONSUMER):
            return
        result = await db.execute(
            select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if not order:
            await mark_processed(db, ProcessedEvent, event_id, CONSUMER)
            await db.commit()
            return

        if event_type == "PaymentSucceeded":
            order.payment_cleared = True
            await maybe_confirm(db, order)
        elif event_type in {"PaymentFailed", "PaymentTimedOut"}:
            order.status = OrderStatus.PAYMENT_FAILED
            await cancel_order(db, order, payload.get("reason") or event_type)
        elif event_type == "InventoryReserved":
            order.inventory_reserved = True
            await maybe_confirm(db, order)
        elif event_type == "InventoryReservationFailed":
            await cancel_order(db, order, payload.get("reason") or "inventory failed")

        await mark_processed(db, ProcessedEvent, event_id, CONSUMER)
        await db.commit()
