from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, require_admin
from app.models import Inventory

router = APIRouter(tags=["Inventory"])


class StockUpdate(BaseModel):
    available_quantity: int = Field(ge=0)


class InventoryResponse(BaseModel):
    product_id: str
    available_quantity: int
    reserved_quantity: int
    total_quantity: int


def _to_response(row: Inventory) -> dict:
    return {
        "product_id": str(row.product_id),
        "available_quantity": row.available_quantity,
        "reserved_quantity": row.reserved_quantity,
        "total_quantity": row.available_quantity + row.reserved_quantity,
    }


@router.get("/inventory/{product_id}", response_model=InventoryResponse)
async def get_stock(product_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Inventory).where(Inventory.product_id == product_id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Inventory not found")
    return _to_response(row)


@router.put("/inventory/{product_id}", response_model=InventoryResponse)
async def upsert_stock(
    product_id: str,
    body: StockUpdate,
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    result = await db.execute(select(Inventory).where(Inventory.product_id == product_id))
    row = result.scalar_one_or_none()
    if row is None:
        row = Inventory(
            product_id=UUID(product_id),
            available_quantity=body.available_quantity,
            reserved_quantity=0,
        )
        db.add(row)
    else:
        row.available_quantity = body.available_quantity
    await db.commit()
    await db.refresh(row)
    return _to_response(row)


@router.get("/admin/inventory")
async def admin_inventory(db: AsyncSession = Depends(get_db), admin=Depends(require_admin)):
    result = await db.execute(select(Inventory))
    return [_to_response(row) for row in result.scalars().all()]
