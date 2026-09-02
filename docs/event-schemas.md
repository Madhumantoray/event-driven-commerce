# Kafka Event Contracts & Schema Reference

This document defines the event contracts, topics, message schemas, and reliability design rules for the **Event-Driven E-Commerce Platform**.

---

## 1. Event Design Rules & Envelope Structure

### 1.1 Core Principles
1. **Events as Immutable Contracts**: Once published, an event schema must not make breaking changes. New fields must be optional; removed fields must be deprecated gracefully.
2. **Standard Base Envelope**: All domain events inherit from `BaseEvent` (`shared.events`) providing metadata for tracing, routing, and idempotency.
3. **At-Least-Once Delivery & Idempotency**: Consumers must track processed `event_id` values in their local `processed_events` table within database transactions.
4. **Correlation Tracing**: The `correlation_id` connects user HTTP requests across all subsequent downstream asynchronous events.

### 1.2 Base Event Envelope Schema

```python
class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))
```

#### Base JSON Envelope Representation
```json
{
  "event_id": "c1f7a064-16a8-48be-a67b-1cb8ff8f0e01",
  "event_type": "OrderCreated",
  "timestamp": "2026-08-26T16:15:00.123456Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "payload": { ... }
}
```

---

## 2. Topic Inventory & Routing Matrix

| Topic Name | Key Producer(s) | Primary Consumer(s) | Events |
|------------|-----------------|---------------------|--------|
| `orders` | Order Service (Outbox) | Payment Service, Inventory Service, Notification Service | `OrderCreated`, `OrderCancelled`, `OrderConfirmed` |
| `payments` | Payment Service | Order Service, Notification Service | `PaymentSucceeded`, `PaymentFailed`, `PaymentTimedOut` |
| `inventory` | Inventory Service | Order Service, Notification Service | `InventoryReserved`, `InventoryReservationFailed`, `InventoryReleased` |
| `notifications` | Order Service, Payment Service, Inventory Service | Notification Service | `NotificationRequested` |
| `dead-letter-queue` | All Consumers (after retry exhaustion) | Admin / Alerting Tools | `DeadLetterEvent` |

---

## 3. Topic: `orders`

### 3.1 `OrderCreated`
Published when a customer completes checkout and the order is persisted in `PENDING` status.

#### Schema Fields
- `order_id` (string, UUID): Order identifier.
- `user_id` (string, UUID): Identifier of the ordering user.
- `total_amount` (float): Total order amount in decimal currency.
- `items` (list): Array of items containing `product_id`, `quantity`, and `unit_price`.
- `payment_method` (object): Payment provider details and client token.

#### Example Payload
```json
{
  "event_id": "5f6f1c4e-60aa-43d9-95e2-63a232f059cb",
  "event_type": "OrderCreated",
  "timestamp": "2026-08-26T16:15:00.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "total_amount": 199.99,
  "currency": "USD",
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "sku": "PROD-TECH-001",
      "quantity": 1,
      "unit_price": 199.99
    }
  ],
  "payment_method": {
    "type": "credit_card",
    "payment_token": "tok_mock_visa_4242"
  }
}
```

---

### 3.2 `OrderCancelled`
Published when an order is cancelled due to payment failure, insufficient stock, or explicit user request.

#### Schema Fields
- `order_id` (string, UUID): Target order identifier.
- `user_id` (string, UUID): Customer identifier.
- `reason` (string): Human-readable reason for cancellation.
- `code` (string): Standardized error code (e.g. `PAYMENT_DECLINED`, `OUT_OF_STOCK`, `USER_REQUESTED`).

#### Example Payload
```json
{
  "event_id": "8a329d67-4581-4fe1-bbd4-28b9d03192f1",
  "event_type": "OrderCancelled",
  "timestamp": "2026-08-26T16:15:05.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "reason": "Payment authorization failed: Insufficient funds",
  "code": "PAYMENT_DECLINED"
}
```

---

### 3.3 `OrderConfirmed`
Published when both payment and stock reservation have successfully completed, moving order status to `CONFIRMED`.

#### Schema Fields
- `order_id` (string, UUID): Confirmed order identifier.
- `user_id` (string, UUID): Customer identifier.
- `payment_id` (string, UUID): Completed payment transaction identifier.
- `confirmed_at` (datetime): Timestamp when confirmation occurred.

#### Example Payload
```json
{
  "event_id": "e3b0c442-98fc-1c14-9afb-4c8996fb9242",
  "event_type": "OrderConfirmed",
  "timestamp": "2026-08-26T16:15:04.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "payment_id": "pay_91028301-8291-4910-8291-102948102938",
  "confirmed_at": "2026-08-26T16:15:04.000000Z"
}
```

---

## 4. Topic: `payments`

### 4.1 `PaymentSucceeded`
Published by Payment Service when payment authorization/capture succeeds.

#### Schema Fields
- `payment_id` (string, UUID): Payment record ID.
- `order_id` (string, UUID): Associated order ID.
- `amount` (float): Charged amount.
- `currency` (string): ISO 4217 currency code.
- `provider_reference` (string): Simulated payment gateway transaction ID.

#### Example Payload
```json
{
  "event_id": "71a24d89-9812-4210-9182-829102938475",
  "event_type": "PaymentSucceeded",
  "timestamp": "2026-08-26T16:15:02.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "payment_id": "pay_91028301-8291-4910-8291-102948102938",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "amount": 199.99,
  "currency": "USD",
  "provider_reference": "ch_simulated_3M7B2X9"
}
```

---

### 4.2 `PaymentFailed`
Published when payment processing is declined by provider or validation fails.

#### Schema Fields
- `order_id` (string, UUID): Associated order ID.
- `error_code` (string): Error code from provider (e.g. `CARD_DECLINED`, `EXPIRED_CARD`, `INSUFFICIENT_FUNDS`).
- `error_message` (string): Descriptive explanation.

#### Example Payload
```json
{
  "event_id": "31b81a29-87c2-4819-9182-102938475612",
  "event_type": "PaymentFailed",
  "timestamp": "2026-08-26T16:15:02.500000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "error_code": "CARD_DECLINED",
  "error_message": "Card issuer declined transaction with error code 51"
}
```

---

### 4.3 `PaymentTimedOut`
Published when the downstream payment gateway fails to respond within the configured timeout window.

#### Schema Fields
- `order_id` (string, UUID): Target order ID.
- `retry_count` (int): Number of connection attempts before timeout.

#### Example Payload
```json
{
  "event_id": "49182039-1928-4820-9182-829102938475",
  "event_type": "PaymentTimedOut",
  "timestamp": "2026-08-26T16:15:08.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "retry_count": 3,
  "timeout_seconds": 5
}
```

---

## 5. Topic: `inventory`

### 5.1 `InventoryReserved`
Published by Inventory Service when requested quantities are reserved against available stock.

#### Schema Fields
- `reservation_id` (string, UUID): Reservation tracking ID.
- `order_id` (string, UUID): Associated order ID.
- `items` (list): Array of reserved items with `product_id` and `quantity`.

#### Example Payload
```json
{
  "event_id": "01928301-9283-4819-9182-829102938475",
  "event_type": "InventoryReserved",
  "timestamp": "2026-08-26T16:15:01.500000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "reservation_id": "res_10293847-5612-4819-9182-829102938475",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "quantity": 1
    }
  ]
}
```

---

### 5.2 `InventoryReservationFailed`
Published when one or more items do not have sufficient stock available.

#### Schema Fields
- `order_id` (string, UUID): Target order ID.
- `failed_items` (list): Details on items with insufficient stock (`product_id`, `requested_quantity`, `available_quantity`).
- `reason` (string): Error description.

#### Example Payload
```json
{
  "event_id": "92810293-8475-4819-9182-829102938475",
  "event_type": "InventoryReservationFailed",
  "timestamp": "2026-08-26T16:15:01.800000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "failed_items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "requested_quantity": 2,
      "available_quantity": 1
    }
  ],
  "reason": "Insufficient stock available for requested quantity"
}
```

---

### 5.3 `InventoryReleased`
Published when previously reserved stock is released back into available inventory (compensating action after order cancellation).

#### Schema Fields
- `order_id` (string, UUID): Cancelled order ID.
- `reservation_id` (string, UUID): Released reservation ID.
- `items` (list): Restocked items and quantities.

#### Example Payload
```json
{
  "event_id": "82910293-8475-4819-9182-019283019283",
  "event_type": "InventoryReleased",
  "timestamp": "2026-08-26T16:15:06.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "order_id": "ord_88291048-2894-4d81-8931-102948102938",
  "reservation_id": "res_10293847-5612-4819-9182-829102938475",
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "quantity": 1
    }
  ]
}
```

---

## 6. Topic: `notifications`

### 6.1 `NotificationRequested`
Published by any service requesting an out-of-band notification (email, SMS, push) to be dispatched.

#### Schema Fields
- `user_id` (string, UUID): Recipient user ID.
- `recipient_email` (string): Recipient email address.
- `channel` (string, enum: `EMAIL`, `SMS`, `IN_APP`): Communication channel.
- `template_id` (string): Template identifier (e.g. `ORDER_CONFIRMATION`, `PAYMENT_FAILED`, `SHIPMENT_UPDATE`).
- `template_data` (object): Key-value pairs inserted into the template.

#### Example Payload
```json
{
  "event_id": "61a29384-8291-4819-9182-829102938475",
  "event_type": "NotificationRequested",
  "timestamp": "2026-08-26T16:15:04.500000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "recipient_email": "jane.doe@example.com",
  "channel": "EMAIL",
  "template_id": "ORDER_CONFIRMATION",
  "template_data": {
    "first_name": "Jane",
    "order_id": "ord_88291048-2894-4d81-8931-102948102938",
    "total_amount": "$199.99",
    "item_count": 1
  }
}
```

---

## 7. Topic: `dead-letter-queue` (DLQ)

### 7.1 `DeadLetterEvent`
Published when a consumer exhausts all configured retries due to fatal exceptions or poison messages.

#### Schema Fields
- `dlq_id` (string, UUID): Unique DLQ entry ID.
- `original_topic` (string): Original source topic name.
- `original_event` (object): Full original event payload.
- `consumer_name` (string): Name of the failing consumer service.
- `error_reason` (string): Stack trace or descriptive error summary.
- `retry_count` (int): Number of failed delivery attempts.

#### Example Payload
```json
{
  "event_id": "00a18273-9182-4819-9182-829102938475",
  "event_type": "DeadLetterEvent",
  "timestamp": "2026-08-26T16:16:30.000000Z",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "original_topic": "notifications",
  "consumer_name": "notification-service-worker",
  "error_reason": "InvalidEmailAddressException: Mail server rejected address 'invalid.user@baddomain'",
  "retry_count": 3,
  "original_event": {
    "event_id": "61a29384-8291-4819-9182-829102938475",
    "event_type": "NotificationRequested",
    "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
    "recipient_email": "invalid.user@baddomain"
  }
}
```
