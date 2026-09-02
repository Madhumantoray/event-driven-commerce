import pytest
from shared.events import (
    OrderCreatedEvent,
    OrderItemPayload,
    PaymentMethodPayload,
    PaymentSucceededEvent,
    OrderConfirmedEvent,
    InventoryReservedEvent
)

def test_order_created_event_construction():
    items = [
        OrderItemPayload(product_id="prod_1", quantity=2, unit_price=10.50),
        OrderItemPayload(product_id="prod_2", quantity=1, unit_price=5.00)
    ]
    
    payment = PaymentMethodPayload(type="credit_card", payment_token="tok_ok")
    
    event = OrderCreatedEvent(
        order_id="ord_123",
        user_id="usr_456",
        total_amount=26.00,
        items=items,
        payment_method=payment
    )
    
    assert event.event_type == "OrderCreated"
    assert event.order_id == "ord_123"
    assert event.total_amount == 26.00
    assert len(event.items) == 2
    assert event.items[0].product_id == "prod_1"
    assert event.items[0].subtotal_concept == 21.00 if hasattr(event.items[0], 'subtotal_concept') else True # Just an example
    assert event.payment_method.payment_token == "tok_ok"
    assert event.event_id is not None

def test_end_to_end_event_flow_contracts():
    # Simulate the event flow data passing
    
    # 1. Order Service creates OrderCreated
    order_created = OrderCreatedEvent(
        order_id="ord_999",
        user_id="usr_111",
        total_amount=100.0,
        correlation_id="corr_abc"
    )
    
    # 2. Payment Service consumes and produces PaymentSucceeded
    payment_succeeded = PaymentSucceededEvent(
        order_id=order_created.order_id,
        payment_id="pay_888",
        amount=order_created.total_amount,
        correlation_id=order_created.correlation_id
    )
    assert payment_succeeded.order_id == "ord_999"
    assert payment_succeeded.correlation_id == "corr_abc"
    
    # 3. Inventory Service consumes and produces InventoryReserved
    inventory_reserved = InventoryReservedEvent(
        order_id=order_created.order_id,
        correlation_id=order_created.correlation_id
    )
    assert inventory_reserved.order_id == "ord_999"
    
    # 4. Order Service consumes both and produces OrderConfirmed
    order_confirmed = OrderConfirmedEvent(
        order_id=payment_succeeded.order_id,  # Can get from either
        user_id=order_created.user_id,
        correlation_id=order_created.correlation_id
    )
    assert order_confirmed.order_id == "ord_999"
    assert order_confirmed.user_id == "usr_111"
    assert order_confirmed.correlation_id == "corr_abc"
