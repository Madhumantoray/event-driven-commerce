from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_user, get_db
from app.models import Order, OrderItem, OrderStatus
from app.schemas import CancelOrderRequest, OrderCreate, OrderListResponse, OrderResponse
from app.services.order_service import cancel_order, enqueue_outbox, serialize_order
from shared.events import OrderCreatedEvent, OrderItemPayload, PaymentMethodPayload
from shared.jwt_auth import TokenUser
from shared.logging import get_correlation_id
from shared.redis_client import enforce_rate_limit

router = APIRouter(prefix="/orders", tags=["Orders"])


async def _load_cart(user: TokenUser, token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=8.0) as client:
        response = await client.get(f"{settings.CART_SERVICE_URL}/cart", headers=headers)
    if response.status_code >= 400:
        raise HTTPException(status_code=400, detail="Unable to load cart")
    return response.json()


async def _clear_cart(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=8.0) as client:
        await client.delete(f"{settings.CART_SERVICE_URL}/cart", headers=headers)


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    body: OrderCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    await enforce_rate_limit(
        request,
        getattr(request.app.state, "redis", None),
        "checkout",
        limit=settings.CHECKOUT_RATE_LIMIT,
    )
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    cart = await _load_cart(user, token)
    if not cart.get("items"):
        raise HTTPException(status_code=400, detail="Cart is empty")

    cid = get_correlation_id()
    items = []
    total = 0.0
    for line in cart["items"]:
        qty = int(line["quantity"])
        price = float(line["unit_price"])
        total += qty * price
        items.append(
            OrderItem(
                product_id=UUID(line["product_id"]),
                quantity=qty,
                unit_price=price,
            )
        )

    order = Order(
        user_id=UUID(user.user_id),
        status=OrderStatus.PENDING,
        total_amount=round(total, 2),
        correlation_id=cid,
        items=items,
    )
    db.add(order)
    await db.flush()

    event = OrderCreatedEvent(
        order_id=str(order.id),
        user_id=user.user_id,
        total_amount=float(order.total_amount),
        items=[
            OrderItemPayload(
                product_id=str(i.product_id),
                quantity=i.quantity,
                unit_price=float(i.unit_price),
            )
            for i in items
        ],
        payment_method=PaymentMethodPayload(
            type=body.payment_method.type,
            payment_token=body.payment_method.payment_token,
        ),
        correlation_id=cid,
    )
    enqueue_outbox(db, event)
    await db.commit()
    await db.refresh(order)
    await _clear_cart(token)

    result = await db.execute(
        select(Order).options(selectinload(Order.items)).where(Order.id == order.id)
    )
    order = result.scalar_one()
    return serialize_order(order)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    filters = [Order.user_id == UUID(user.user_id)]
    if user.role == "admin":
        filters = []
    query = select(Order).options(selectinload(Order.items))
    for f in filters:
        query = query.where(f)
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    result = await db.execute(query.order_by(Order.created_at.desc()).offset((page - 1) * size).limit(size))
    orders = result.scalars().unique().all()
    return {
        "items": [serialize_order(o) for o in orders],
        "total": total,
        "page": page,
        "size": size,
    }


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    result = await db.execute(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role != "admin" and str(order.user_id) != user.user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return serialize_order(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel(
    order_id: str,
    body: CancelOrderRequest,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    result = await db.execute(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role != "admin" and str(order.user_id) != user.user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        await cancel_order(db, order, body.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await db.commit()
    await db.refresh(order)
    return serialize_order(order)
