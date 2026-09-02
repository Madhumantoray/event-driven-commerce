from datetime import datetime

from pydantic import BaseModel, Field


class PaymentMethodIn(BaseModel):
    type: str = "credit_card"
    payment_token: str = "tok_ok"


class ShippingAddressIn(BaseModel):
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


class OrderCreate(BaseModel):
    payment_method: PaymentMethodIn = Field(default_factory=PaymentMethodIn)
    shipping_address: ShippingAddressIn | None = None


class CancelOrderRequest(BaseModel):
    reason: str = "Customer requested cancellation"


class OrderItemResponse(BaseModel):
    product_id: str
    quantity: int
    unit_price: float


class OrderResponse(BaseModel):
    id: str
    user_id: str
    status: str
    total_amount: float
    items: list[OrderItemResponse]
    correlation_id: str | None = None
    cancellation_reason: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    size: int
