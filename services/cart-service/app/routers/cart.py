import json
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_user, get_db
from app.models import CartItem
from app.schemas import CartItemCreate, CartItemResponse, CartItemUpdate, CartResponse
from shared.jwt_auth import TokenUser
from shared.redis_client import cache_delete, cache_get, cache_set

router = APIRouter(prefix="/cart", tags=["Cart"])


def _cart_key(user_id: str) -> str:
    return f"cart:{user_id}"


async def _product(product_id: str) -> dict:
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{settings.PRODUCT_SERVICE_URL}/products/{product_id}")
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Product not found")
    response.raise_for_status()
    return response.json()


async def _available(product_id: str) -> int | None:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.INVENTORY_SERVICE_URL}/inventory/{product_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return int(response.json().get("available_quantity", 0))
    except Exception:
        return None


async def _build_cart(db: AsyncSession, user_id: str, redis) -> CartResponse:
    result = await db.execute(select(CartItem).where(CartItem.user_id == user_id))
    rows = result.scalars().all()
    items: list[CartItemResponse] = []
    total = 0.0
    total_qty = 0
    for row in rows:
        product = await _product(str(row.product_id))
        unit = float(product["price"])
        subtotal = unit * row.quantity
        total += subtotal
        total_qty += row.quantity
        items.append(
            CartItemResponse(
                product_id=str(row.product_id),
                sku=product.get("sku"),
                name=product.get("name"),
                quantity=row.quantity,
                unit_price=unit,
                subtotal=round(subtotal, 2),
            )
        )
    cart = CartResponse(
        user_id=user_id,
        items=items,
        total_items=total_qty,
        total_amount=round(total, 2),
    )
    await cache_set(redis, _cart_key(user_id), cart.model_dump_json(), 300)
    return cart


@router.get("", response_model=CartResponse)
async def get_cart(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    redis = getattr(request.app.state, "redis", None)
    cached = await cache_get(redis, _cart_key(user.user_id))
    if cached:
        return CartResponse.model_validate_json(cached)
    return await _build_cart(db, user.user_id, redis)


@router.post("/items", response_model=CartResponse)
async def add_item(
    body: CartItemCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    product = await _product(body.product_id)
    if not product.get("is_active", True):
        raise HTTPException(status_code=400, detail="Product is not available")
    available = await _available(body.product_id)
    if available is not None and body.quantity > available:
        raise HTTPException(status_code=409, detail="Insufficient inventory")

    result = await db.execute(
        select(CartItem).where(
            CartItem.user_id == user.user_id,
            CartItem.product_id == UUID(body.product_id),
        )
    )
    item = result.scalar_one_or_none()
    if item:
        item.quantity += body.quantity
    else:
        item = CartItem(user_id=UUID(user.user_id), product_id=UUID(body.product_id), quantity=body.quantity)
        db.add(item)
    await db.commit()
    redis = getattr(request.app.state, "redis", None)
    await cache_delete(redis, _cart_key(user.user_id))
    return await _build_cart(db, user.user_id, redis)


@router.put("/items/{product_id}", response_model=CartResponse)
async def update_item(
    product_id: str,
    body: CartItemUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    result = await db.execute(
        select(CartItem).where(
            CartItem.user_id == user.user_id,
            CartItem.product_id == UUID(product_id),
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    item.quantity = body.quantity
    await db.commit()
    redis = getattr(request.app.state, "redis", None)
    await cache_delete(redis, _cart_key(user.user_id))
    return await _build_cart(db, user.user_id, redis)


@router.delete("/items/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_item(
    product_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    result = await db.execute(
        select(CartItem).where(
            CartItem.user_id == user.user_id,
            CartItem.product_id == UUID(product_id),
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    await db.delete(item)
    await db.commit()
    redis = getattr(request.app.state, "redis", None)
    await cache_delete(redis, _cart_key(user.user_id))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    result = await db.execute(select(CartItem).where(CartItem.user_id == user.user_id))
    for item in result.scalars().all():
        await db.delete(item)
    await db.commit()
    redis = getattr(request.app.state, "redis", None)
    await cache_delete(redis, _cart_key(user.user_id))
