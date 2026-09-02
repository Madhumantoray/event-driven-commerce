```mermaid
sequenceDiagram
    participant Kafka
    participant DB as Postgres (Inventory)
    participant Inventory as Inventory Service

    Kafka-->>Inventory: Consume OrderCreated
    
    Inventory->>DB: BEGIN TRANSACTION
    
    Inventory->>DB: SELECT ... FOR UPDATE (Lock Row)
    DB-->>Inventory: Return current stock
    
    alt Sufficient Stock
        Note over Inventory: available -= qty<br/>reserved += qty
        Inventory->>DB: UPDATE inventory
        Inventory->>DB: INSERT outbox_event (InventoryReserved)
        Inventory->>DB: COMMIT
        Note over Inventory: Publish to Kafka
    else Insufficient Stock
        Inventory->>DB: ROLLBACK
        Inventory->>DB: INSERT outbox_event (InventoryReservationFailed)
        Note over Inventory: Publish to Kafka
    end
```
