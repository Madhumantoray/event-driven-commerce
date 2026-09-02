```mermaid
sequenceDiagram
    actor User
    participant Order as Order Service
    participant Kafka
    participant Payment as Payment Service
    participant Inventory as Inventory Service
    participant Notification as Notification Service

    User->>Order: POST /orders (checkout)
    Order->>Kafka: Publish OrderCreated
    
    par Parallel Consumers
        Kafka-->>Payment: Consume OrderCreated
        Note over Payment: Payment fails (tok_fail)
        Payment->>Kafka: Publish PaymentFailed
        
        Kafka-->>Inventory: Consume OrderCreated
        Note over Inventory: Reserve stock
        Inventory->>Kafka: Publish InventoryReserved
    end
    
    Kafka-->>Order: Consume PaymentFailed
    Note over Order: Transition to CANCELLED
    Order->>Kafka: Publish OrderCancelled
    Order->>Kafka: Publish NotificationRequested
    
    Kafka-->>Inventory: Consume OrderCancelled
    Note over Inventory: Release reserved stock
    Inventory->>Kafka: Publish InventoryReleased
    
    Kafka-->>Notification: Consume NotificationRequested
    Note over Notification: Send cancellation email
```
