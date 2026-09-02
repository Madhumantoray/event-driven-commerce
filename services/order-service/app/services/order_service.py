import json
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, OrderStatus, OutboxEvent
from shared.events import NotificationRequestedEvent, OrderCancelledEvent, OrderConfirmedEvent
from shared.logging import get_correlation_id
from shared.order_state import require_transition


def enqueue_outbox(db: AsyncSession, event) -> None:
    db.add(
        OutboxEvent(
            aggregate_type="order",
            aggregate_id=str(getattr(event, "order_id", "")),
            event_type=event.event_type,
            payload=event.model_dump_json(),
        )
    )


def serialize_order(order: Order) -> dict:
    return {
        "id": str(order.id),
        "user_id": str(order.user_id),
        "status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "total_amount": float(order.total_amount),
        "items": [
            {
                "product_id": str(item.product_id),
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
            }
            for item in (order.items or [])
        ],
        "correlation_id": order.correlation_id,
        "cancellation_reason": order.cancellation_reason,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


async def maybe_confirm(db: AsyncSession, order: Order) -> None:
    if order.status != OrderStatus.PENDING:
        return
    if order.payment_cleared and order.inventory_reserved:
        require_transition(getattr(order.status, "value", order.status), OrderStatus.CONFIRMED.value)
        order.status = OrderStatus.CONFIRMED
        cid = order.correlation_id or get_correlation_id()
        enqueue_outbox(
            db,
            OrderConfirmedEvent(order_id=str(order.id), user_id=str(order.user_id), correlation_id=cid),
        )
        enqueue_outbox(
            db,
            NotificationRequestedEvent(
                user_id=str(order.user_id),
                message=f"Order {order.id} confirmed",
                correlation_id=cid,
            ),
        )


async def cancel_order(db: AsyncSession, order: Order, reason: str) -> None:
    if order.status in {OrderStatus.CANCELLED, OrderStatus.DELIVERED}:
        return
    require_transition(getattr(order.status, "value", order.status), OrderStatus.CANCELLED.value)
    order.status = OrderStatus.CANCELLED
    order.cancellation_reason = reason
    cid = order.correlation_id or get_correlation_id()
    enqueue_outbox(
        db,
        OrderCancelledEvent(
            order_id=str(order.id),
            user_id=str(order.user_id),
            reason=reason,
            correlation_id=cid,
        ),
    )
    enqueue_outbox(
        db,
        NotificationRequestedEvent(
            user_id=str(order.user_id),
            message=f"Order {order.id} cancelled: {reason}",
            correlation_id=cid,
        ),
    )
