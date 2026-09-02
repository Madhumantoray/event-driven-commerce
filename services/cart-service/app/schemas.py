from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    product_id: str
    quantity: int = Field(ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemResponse(BaseModel):
    product_id: str
    sku: str | None = None
    name: str | None = None
    quantity: int
    unit_price: float | None = None
    subtotal: float | None = None


class CartResponse(BaseModel):
    user_id: str
    items: list[CartItemResponse]
    total_items: int
    total_amount: float
