import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Inventory, InventoryReservation, OutboxEvent, ProcessedEvent, ReservationStatus
from shared.events import (
    InventoryReleasedEvent,
    InventoryReservationFailedEvent,
    InventoryReservedEvent,
)
from shared.idempotency import already_processed, mark_processed
from shared.inventory_rules import InsufficientStockError, apply_confirm, apply_release, apply_reserve
from shared.logging import set_correlation_id

CONSUMER = "inventory-service"


def _enqueue(db: AsyncSession, event) -> None:
    db.add(
        OutboxEvent(
            aggregate_type="inventory",
            aggregate_id=str(getattr(event, "order_id", "")),
            event_type=event.event_type,
            payload=event.model_dump_json(),
        )
    )


async def _lock_row(db: AsyncSession, product_id) -> Inventory | None:
    result = await db.execute(
        select(Inventory).where(Inventory.product_id == product_id).with_for_update()
    )
    return result.scalar_one_or_none()


async def handle_event(session_factory, payload: dict) -> None:
    event_type = payload.get("event_type")
    event_id = payload.get("event_id")
    order_id = payload.get("order_id")
    cid = str(payload.get("correlation_id") or "")
    if cid:
        set_correlation_id(cid)
    if not event_id or not order_id:
        return
    if event_type not in {
        "OrderCreated",
        "OrderCancelled",
        "OrderConfirmed",
        "PaymentFailed",
        "PaymentTimedOut",
    }:
        return

    async with session_factory() as db:
        if await already_processed(db, ProcessedEvent, event_id, CONSUMER):
            return
        try:
            if event_type == "OrderCreated":
                await _reserve(db, payload, cid)
            elif event_type in {"OrderCancelled", "PaymentFailed", "PaymentTimedOut"}:
                await _release(db, order_id, cid)
            elif event_type == "OrderConfirmed":
                await _confirm(db, order_id)
            await mark_processed(db, ProcessedEvent, event_id, CONSUMER)
            await db.commit()
        except InsufficientStockError as exc:
            await db.rollback()
            async with session_factory() as db2:
                if not await already_processed(db2, ProcessedEvent, event_id, CONSUMER):
                    _enqueue(
                        db2,
                        InventoryReservationFailedEvent(
                            order_id=order_id, reason=str(exc), correlation_id=cid
                        ),
                    )
                    await mark_processed(db2, ProcessedEvent, event_id, CONSUMER)
                    await db2.commit()


async def _reserve(db: AsyncSession, payload: dict, cid: str) -> None:
    order_id = payload["order_id"]
    items = payload.get("items") or []
    existing = await db.execute(
        select(InventoryReservation).where(
            InventoryReservation.order_id == uuid.UUID(order_id),
            InventoryReservation.status == ReservationStatus.ACTIVE,
        )
    )
    if existing.scalars().first():
        _enqueue(db, InventoryReservedEvent(order_id=order_id, correlation_id=cid))
        return

    for item in items:
        product_id = uuid.UUID(item["product_id"])
        qty = int(item["quantity"])
        row = await _lock_row(db, product_id)
        if row is None:
            raise InsufficientStockError(f"No inventory record for {product_id}")
        row.available_quantity, row.reserved_quantity = apply_reserve(
            row.available_quantity, row.reserved_quantity, qty
        )
        row.updated_at = datetime.utcnow()
        db.add(
            InventoryReservation(
                order_id=uuid.UUID(order_id),
                product_id=product_id,
                quantity=qty,
                status=ReservationStatus.ACTIVE,
            )
        )
    _enqueue(db, InventoryReservedEvent(order_id=order_id, correlation_id=cid))


async def _release(db: AsyncSession, order_id: str, cid: str) -> None:
    result = await db.execute(
        select(InventoryReservation).where(InventoryReservation.order_id == uuid.UUID(order_id))
    )
    reservations = result.scalars().all()
    released = False
    for reservation in reservations:
        if reservation.status != ReservationStatus.ACTIVE:
            continue
        row = await _lock_row(db, reservation.product_id)
        if row:
            row.available_quantity, row.reserved_quantity = apply_release(
                row.available_quantity, row.reserved_quantity, reservation.quantity
            )
            row.updated_at = datetime.utcnow()
        reservation.status = ReservationStatus.RELEASED
        released = True
    if released:
        _enqueue(db, InventoryReleasedEvent(order_id=order_id, correlation_id=cid))


async def _confirm(db: AsyncSession, order_id: str) -> None:
    result = await db.execute(
        select(InventoryReservation).where(InventoryReservation.order_id == uuid.UUID(order_id))
    )
    for reservation in result.scalars().all():
        if reservation.status != ReservationStatus.ACTIVE:
            continue
        row = await _lock_row(db, reservation.product_id)
        if row:
            row.reserved_quantity = apply_confirm(row.reserved_quantity, reservation.quantity)
            row.updated_at = datetime.utcnow()
        reservation.status = ReservationStatus.CONFIRMED
