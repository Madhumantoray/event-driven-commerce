```mermaid
sequenceDiagram
    actor User
    participant Order as Order Service
    participant Outbox as Outbox Publisher
    participant Kafka
    participant Payment as Payment Service
    participant Inventory as Inventory Service
    participant Notification as Notification Service

    User->>Order: POST /orders (checkout)
    Note over Order: Create PENDING order
    Order->>Order DB: Save Order + OrderCreated outbox event (Transaction)
    Order-->>User: 201 Created (Order PENDING)
    
    Outbox->>Order DB: Poll for pending events
    Outbox->>Kafka: Publish OrderCreated
    Outbox->>Order DB: Mark event published
    
    par Parallel Consumers
        Kafka-->>Payment: Consume OrderCreated
        Note over Payment: Simulate payment (tok_ok)
        Payment->>Kafka: Publish PaymentSucceeded (via outbox)
        
        Kafka-->>Inventory: Consume OrderCreated
        Note over Inventory: Reserve stock (SELECT FOR UPDATE)
        Inventory->>Kafka: Publish InventoryReserved (via outbox)
    end
    
    par Parallel Saga Coordination
        Kafka-->>Order: Consume PaymentSucceeded
        Note over Order: Set payment_cleared = true
        
        Kafka-->>Order: Consume InventoryReserved
        Note over Order: Set inventory_reserved = true
    end
    
    Note over Order: Both true? Transition to CONFIRMED
    Order->>Kafka: Publish OrderConfirmed
    Order->>Kafka: Publish NotificationRequested
    
    Kafka-->>Notification: Consume NotificationRequested
    Note over Notification: Store & Send notification
```
