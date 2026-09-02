from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))

    model_config = ConfigDict(from_attributes=True)


class OrderItemPayload(BaseModel):
    product_id: str
    sku: str | None = None
    quantity: int
    unit_price: float


class PaymentMethodPayload(BaseModel):
    type: str = "credit_card"
    payment_token: str = "tok_ok"


class OrderCreatedEvent(BaseEvent):
    event_type: str = "OrderCreated"
    order_id: str
    user_id: str
    total_amount: float
    currency: str = "USD"
    items: list[OrderItemPayload] = Field(default_factory=list)
    payment_method: PaymentMethodPayload | None = None


class OrderCancelledEvent(BaseEvent):
    event_type: str = "OrderCancelled"
    order_id: str
    user_id: str
    reason: str = ""


class OrderConfirmedEvent(BaseEvent):
    event_type: str = "OrderConfirmed"
    order_id: str
    user_id: str


class PaymentSucceededEvent(BaseEvent):
    event_type: str = "PaymentSucceeded"
    order_id: str
    payment_id: str
    amount: float = 0.0


class PaymentFailedEvent(BaseEvent):
    event_type: str = "PaymentFailed"
    order_id: str
    reason: str
    payment_id: str | None = None


class PaymentTimedOutEvent(BaseEvent):
    event_type: str = "PaymentTimedOut"
    order_id: str
    payment_id: str
    reason: str = "Payment provider timed out"


class InventoryReservedEvent(BaseEvent):
    event_type: str = "InventoryReserved"
    order_id: str


class InventoryReservationFailedEvent(BaseEvent):
    event_type: str = "InventoryReservationFailed"
    order_id: str
    reason: str


class InventoryReleasedEvent(BaseEvent):
    event_type: str = "InventoryReleased"
    order_id: str


class NotificationRequestedEvent(BaseEvent):
    event_type: str = "NotificationRequested"
    user_id: str
    message: str
    notification_type: str = "email"


class DeadLetterEvent(BaseEvent):
    event_type: str = "DeadLetterEvent"
    original_topic: str
    original_event_type: str
    error_message: str
    retry_count: int = 0
    payload: dict[str, Any] = Field(default_factory=dict)


TOPICS = {
    "orders": "orders",
    "payments": "payments",
    "inventory": "inventory",
    "notifications": "notifications",
    "dlq": "dead-letter-queue",
}
