# Architecture Documentation

## 1. System Overview & Design Philosophy

The **Event-Driven E-Commerce Platform** is designed as a distributed, production-grade microservices system. It models a modern cloud backend where high availability, loose coupling, data isolation, and resilient asynchronous processing are first-class architectural concerns.

```
                         +-----------------------------------+
                         |           Next.js Client          |
                         +-----------------+-----------------+
                                           |
                                           v
                         +-----------------------------------+
                         |         API Gateway (8000)        |
                         +-----------------+-----------------+
                                           |
         +------------------------+--------+------------------------+
         |                        |                                 |
         v                        v                                 v
+-----------------+      +-----------------+               +-----------------+
|   Auth Service  |      | Product Service |               |   Cart Service  |
|     (8001)      |      |     (8002)      |               |     (8003)      |
+--------+--------+      +--------+--------+               +--------+--------+
         |                        |                                 |
         |                        +----------------+                |
         |                                         |                |
         |                                         v                |
         |                                 +-----------------+      |
         |                                 |  Order Service  |<-----+
         |                                 |     (8004)      |
         |                                 +--------+--------+
         |                                          |
         |                                          v (Transactional Outbox)
         |                                 +-----------------+
         |                                 |   Apache Kafka  |
         |                                 +--------+--------+
         |                                          |
         |                        +-----------------+-----------------+
         |                        |                 |                 |
         |                        v                 v                 v
         |                 +-------------+   +-------------+   +-------------+
         |                 |   Payment   |   |  Inventory  |   |Notification |
         |                 |   Service   |   |   Service   |   |   Service   |
         |                 |   (8005)    |   |   (8006)    |   |   (8007)    |
         |                 +------+------+   +------+------+   +------+------+
         |                        |                 |                 |
         +------------------------+--------+--------+-----------------+
                                           |
                                           v
                       +---------------------------------------+
                       | PostgreSQL 16 (Isolated DB per Service)|
                       | Redis 7 (Caching & Ephemeral State)   |
                       +---------------------------------------+
```

### Core Design Principles

1. **Bounded Contexts (Domain-Driven Design)**: Each service owns its domain logic, entities, and database schema completely. No cross-database joins or direct multi-database queries are permitted.
2. **Pragmatic Sync vs. Async Separation**:
   - **Synchronous REST (HTTP/JSON)**: Used for interactive, low-latency user queries and commands where immediate feedback is required (e.g., authentication, catalog browsing, cart operations, checkout initiation).
   - **Asynchronous Event-Driven (Apache Kafka)**: Used for cross-service workflows, state transitions, side-effects, and background jobs (e.g., payment execution, inventory reservation/release, email notifications).
3. **Database-per-Service**: Services maintain autonomous PostgreSQL databases (`auth_db`, `product_db`, `cart_db`, `order_db`, `payment_db`, `inventory_db`, `notification_db`) hosted within a single logical DBMS instance for local development, enabling distinct schemas and independent migration lifecycles.
4. **Resilience & Fault Tolerance**: Microservices must handle partial network outages, downstream service delays, and transient failures gracefully using the Transactional Outbox pattern, idempotent consumers, exponential backoff retries, and Dead-Letter Queues (DLQ).
5. **Observability by Default**: Every request propagates a `correlation_id` (or `request_id`) across HTTP headers, service logs (via `python-json-logger`), and Kafka event envelopes for end-to-end distributed tracing.

---

## 2. Service Responsibilities

```mermaid
classDiagram
    class AuthService {
        +register_user()
        +authenticate()
        +issue_tokens()
        +manage_roles()
    }
    class ProductService {
        +create_product()
        +update_product()
        +search_catalog()
        +manage_categories()
    }
    class CartService {
        +add_item()
        +update_quantity()
        +get_cart()
        +clear_cart()
    }
    class OrderService {
        +create_order()
        +orchestrate_saga()
        +cancel_order()
        +get_order_status()
    }
    class PaymentService {
        +process_payment()
        +refund_payment()
        +publish_payment_status()
    }
    class InventoryService {
        +reserve_stock()
        +release_stock()
        +deduct_stock()
        +check_availability()
    }
    class NotificationService {
        +send_email()
        +send_sms()
        +record_delivery_status()
    }

    AuthService ..> ProductService : Authenticates Client
    ProductService ..> CartService : Catalog Reference
    CartService ..> OrderService : Initiates Order
    OrderService ..> PaymentService : OrderCreated Event
    OrderService ..> InventoryService : OrderCreated Event
    PaymentService ..> OrderService : PaymentSucceeded / PaymentFailed
    InventoryService ..> OrderService : InventoryReserved / Failed
    OrderService ..> NotificationService : NotificationRequested
```

### 2.1 Auth / User Service (Port 8001)
- **Domain**: Identity, authentication, authorization, and customer profiles.
- **Key Capabilities**:
  - User registration with email uniqueness validation and bcrypt password hashing.
  - JWT token generation (access tokens with 30-minute expiry; refresh tokens with 7-day expiry).
  - Role-Based Access Control (RBAC) with `customer` and `admin` roles.
  - Token refresh and revocation lifecycle.
- **Database Tables**: `users`, `refresh_tokens`, `roles`.

### 2.2 Product Service (Port 8002)
- **Domain**: Product catalog management, taxonomy, and search.
- **Key Capabilities**:
  - Product CRUD with unique SKU constraints and pricing.
  - Category hierarchy management.
  - High-performance catalog browsing with filtering, pagination, and full-text search.
  - Redis cache-aside acceleration for product details and category trees.
- **Database Tables**: `products`, `categories`, `product_images`.

### 2.3 Cart Service (Port 8003)
- **Domain**: Active user shopping sessions and item staging.
- **Key Capabilities**:
  - Add, update, remove items, and clear cart.
  - High-throughput Redis storage for ephemeral cart state (`cart:{user_id}`).
  - Pre-checkout validation of product status.
- **Database Tables / Keys**: Redis hash/JSON structures; optional persistent backup `cart_items`.

### 2.4 Order Service (Port 8004)
- **Domain**: Order state machine, checkout orchestration, and lifecycle coordinator.
- **Key Capabilities**:
  - Creates orders in `PENDING` state.
  - Transactional Outbox pattern: records `OrderCreated` events atomically in the same database transaction as the order.
  - State machine transitions: `PENDING` -> `CONFIRMED` / `CANCELLED` -> `FULFILLED`.
  - Saga coordinator listening to payment and inventory outcomes to finalize or rollback orders.
- **Database Tables**: `orders`, `order_items`, `outbox_events`.

### 2.5 Payment Service (Port 8005)
- **Domain**: Payment authorization, capture, simulated gateway integration, and refunds.
- **Key Capabilities**:
  - Consumes `OrderCreated` events and executes simulated payment processing.
  - Handles success, decline, and timeout failure cases.
  - Emits `PaymentSucceeded`, `PaymentFailed`, or `PaymentTimedOut` events.
  - Idempotent execution using payment reference keys and `processed_events`.
- **Database Tables**: `payments`, `processed_events`.

### 2.6 Inventory Service (Port 8006)
- **Domain**: Real-time stock levels, reservations, and allocation guarantees.
- **Key Capabilities**:
  - Manages warehouse stock levels with non-negative constraints (`CHECK (available_quantity >= 0)`).
  - Consumes `OrderCreated` to reserve stock atomically.
  - Releases reservations if orders fail or are cancelled (`InventoryReleased`).
  - Emits `InventoryReserved` or `InventoryReservationFailed`.
  - Prevents race conditions during flash sales or low stock via row-level locking (`SELECT ... FOR UPDATE`).
- **Database Tables**: `inventory`, `inventory_reservations`, `processed_events`.

### 2.7 Notification Service (Port 8007)
- **Domain**: Customer messaging and transactional alert delivery.
- **Key Capabilities**:
  - Consumes `NotificationRequested` and order lifecycle events.
  - Simulates multi-channel delivery (Email, SMS, in-app push notifications).
  - Implements retry policies and forwards poisoned messages to a Dead-Letter Queue (DLQ).
- **Database Tables**: `notifications`, `processed_events`.

---

## 3. Data Flow & Event Choreography

### 3.1 Synchronous REST Request-Response Flow
For customer browsing, authentication, and cart updates, the client interacts directly with the API Gateway / Services over HTTP:

1. **Client -> API Gateway**: Sends `POST /auth/login` -> Auth Service validates credentials and returns access/refresh JWT tokens.
2. **Client -> API Gateway**: Sends `GET /products?category_id=1` -> Product Service checks Redis cache; on miss, queries PostgreSQL `product_db`, caches the result with TTL, and returns JSON.
3. **Client -> API Gateway**: Sends `POST /cart/items` -> Cart Service mutates Redis session state.

### 3.2 Asynchronous Event Choreography: Order Checkout Workflow

#### A. Happy Path (Successful Checkout)

```
[Client]                [Order Svc]            [Kafka]             [Payment Svc]        [Inventory Svc]       [Notification Svc]
   |                         |                    |                      |                     |                      |
   |-- POST /orders -------->|                    |                      |                     |                      |
   |                         |-- (DB Txn:         |                      |                     |                      |
   |                         |   Create PENDING   |                      |                     |                      |
   |                         |   + Outbox record) |                      |                     |                      |
   |<- 201 Created (PENDING)-|                    |                      |                     |                      |
   |                         |-- Outbox Relay --->|                      |                     |                      |
   |                         |   orders topic     |                      |                     |                      |
   |                         |   (OrderCreated)   |                      |                     |                      |
   |                         |                    |-- OrderCreated ----->|                     |                      |
   |                         |                    |-- OrderCreated --------------------------->|                      |
   |                         |                    |                      |-- (Process Charge)  |-- (Reserve Stock)    |
   |                         |                    |                      |   [Txn: payments]   |   [SELECT FOR UPDATE]|
   |                         |                    |<- PaymentSucceeded --|                     |                      |
   |                         |                    |<- InventoryReserved -----------------------|                      |
   |                         |                    |                                                                   |
   |                         |<- Both Succeeded --|                                                                   |
   |                         |-- (Update Order:   |                                                                   |
   |                         |   CONFIRMED)       |                                                                   |
   |                         |-- Publish -------->|                                                                   |
   |                         |   OrderConfirmed   |                                                                   |
   |                         |                    |-- OrderConfirmed ------------------------------------------------>|
   |                         |                    |                                                                   |-- (Send Email)
   |                         |                    |                                                                   |   [Txn: notifications]
```

1. **Order Creation**: Client calls `POST /orders`. Order Service inserts order in `PENDING` status and writes an `OrderCreated` record into `outbox_events` within the **same local ACID transaction**.
2. **Outbox Publishing**: An asynchronous background publisher polls/streams pending outbox events and pushes `OrderCreated` to the Kafka `orders` topic.
3. **Parallel Consumption**:
   - **Payment Service** consumes `OrderCreated`, runs payment simulation, records payment, and emits `PaymentSucceeded` to the `payments` topic.
   - **Inventory Service** consumes `OrderCreated`, performs atomic reservation (`SELECT ... FOR UPDATE`), records the reservation, and emits `InventoryReserved` to the `inventory` topic.
4. **Order Confirmation**: Order Service consumes both `PaymentSucceeded` and `InventoryReserved` matching the `correlation_id`, transitions order status to `CONFIRMED`, and publishes `NotificationRequested`.
5. **Notification**: Notification Service consumes `NotificationRequested` and logs/records customer confirmation.

---

#### B. Failure Path: Payment Declined / Insufficient Stock

```
[OrderCreated]
     |
     +---> [Payment Service]   --> PaymentFailed (Declined/Insufficient Funds)
     |
     +---> [Inventory Service] --> InventoryReserved
     |
     v
[Order Service Coordinator]
     |-- Consumes PaymentFailed
     |-- Transitions Order to CANCELLED
     |-- Emits OrderCancelled
     v
[Inventory Service]
     |-- Consumes OrderCancelled
     |-- Releases Reserved Stock (InventoryReleased)
     v
[Notification Service]
     |-- Consumes OrderCancelled
     |-- Sends Payment Failure & Cancellation Email
```

When compensation is needed, the saga triggers rollback actions:
- If Payment fails: Order is `CANCELLED`, Inventory reservation is released via `InventoryReleased`.
- If Inventory reservation fails (out of stock): Order is `CANCELLED`, Payment is refunded/voided, and user is notified.

---

## 4. Database Architecture & Storage Strategy

### 4.1 Logical Database Isolation

To prevent coupling and maintain strict microservice autonomy, each service has its own dedicated database in PostgreSQL:

| Service | Database Name | Primary Storage Role | Key Tables |
|---------|---------------|----------------------|------------|
| Auth | `auth_db` | Identity, credentials, access control | `users`, `refresh_tokens`, `roles` |
| Product | `product_db` | Product catalog and category hierarchy | `products`, `categories`, `product_images` |
| Cart | `cart_db` | Optional persistent backup for cart items | `cart_items` |
| Order | `order_db` | Order records, line items, transactional outbox | `orders`, `order_items`, `outbox_events` |
| Payment | `payment_db` | Payment transactions and idempotency logs | `payments`, `processed_events` |
| Inventory | `inventory_db` | Stock counts, active reservations, event log | `inventory`, `inventory_reservations`, `processed_events` |
| Notification | `notification_db` | Dispatch history, logs, dead-letter items | `notifications`, `processed_events` |

### 4.2 Relational Data Modeling & Constraints

- **Primary Keys**: Integer auto-incrementing or UUIDs depending on domain distribution requirements.
- **Foreign Keys**: Enforced within individual service schemas (e.g., `order_items.order_id -> orders.id`). Cross-service references (e.g., `orders.user_id` or `order_items.product_id`) are stored as scalar foreign identifiers without database-level constraints.
- **Integrity Constraints**: Strict `NOT NULL`, `UNIQUE(sku)`, `UNIQUE(email)`, and `CHECK (available_quantity >= 0)`.
- **Schema Migrations**: Managed independently per service via **Alembic**. Alembic migrations use synchronous database connections (`postgresql://`) derived dynamically from runtime async connection strings (`postgresql+asyncpg://`).

### 4.3 Redis Caching & In-Memory State

Redis 7 serves as the fast caching and ephemeral data tier:

1. **Product Cache**:
   - `product:{id}`: Serialized product details (JSON / hash) with a 60-minute TTL.
   - Cache-aside strategy: On read, check Redis first; on miss, fetch from PostgreSQL and write to Redis. On product update/delete, evict `product:{id}` immediately.
2. **Cart Acceleration**:
   - `cart:{user_id}`: High-speed hash/list representation for user carts, avoiding repeated disk I/O during shopping sessions.
3. **Rate Limiting**:
   - `rate:{client_ip|user_id}:{minute}`: Redis atomic increment counters (`INCR`) with 60-second TTL to protect against brute-force and DDoS attacks.

---

## 5. Security Model

```
+---------------+     POST /auth/login     +-----------------+
|  Client / UI  | -----------------------> |   Auth Service  |
|               | <----------------------- | (bcrypt verify) |
+-------+-------+     JWT Tokens Issued    +-----------------+
        |
        |  Authorization: Bearer <access_token>
        v
+------------------------------------------------------------+
|                    Protected Microservice                  |
|  1. Extract Authorization Header                           |
|  2. Cryptographically Verify Signature (shared secret/key) |
|  3. Validate Expiration (`exp`) and Issuer (`iss`)         |
|  4. Extract `sub` (user_id) and `role` (`customer`/`admin`)|
|  5. Enforce RBAC permissions on target endpoint            |
+------------------------------------------------------------+
```

### 5.1 Authentication (JWT Lifecycle)
- **Password Security**: Plaintext passwords are never stored. Passwords are salted and hashed using `bcrypt` (work factor 12).
- **Access Tokens**: Short-lived (30 minutes), signed with `HS256` or `RS256`, carrying claims: `sub` (user ID), `email`, `role`, and `exp`.
- **Refresh Tokens**: Long-lived (7 days), stored securely in `auth_db` to support token rotation and instant revocation.

### 5.2 Role-Based Access Control (RBAC)
- **Roles**:
  - `customer`: Can view products, manage own cart, create orders, view own order history.
  - `admin`: Can create/update/delete products and categories, view global inventory, monitor system dead-letter queues and events.
- **Enforcement**: FastAPI dependency injection (`Depends(get_current_user)`, `Depends(require_admin)`).

### 5.3 Data Protection & Operational Security
- Strict parameter and body validation using Pydantic v2.
- Parameterized SQL queries via SQLAlchemy to eliminate SQL injection vulnerabilities.
- Sensitive fields (passwords, JWT secrets, payment tokens) are masked in structured logs.
- CORS restricted to known client domains in production.

---

## 6. Event-Driven Reliability & Distributed Systems Patterns

```mermaid
flowchart TD
    subgraph OrderService Transaction
        DBWrite[1. Insert Order Status=PENDING] --> OutboxWrite[2. Insert OutboxEvent]
    end

    OutboxWrite --> Relay[Outbox Relay Worker]
    Relay -->|Publish| KafkaTopic[Kafka Topic: orders]

    KafkaTopic --> Consumer[Inventory / Payment Consumer]
    
    subgraph Idempotent Consumer Execution
        CheckProcessed{Event ID in processed_events?}
        CheckProcessed -- Yes --> Ack[Acknowledge & Skip]
        CheckProcessed -- No --> ProcessLogic[Execute Business Logic]
        ProcessLogic --> RecordProcessed[Insert event_id in processed_events]
        RecordProcessed --> CommitOffset[Commit Kafka Offset]
    end

    Consumer --> CheckProcessed
```

### 6.1 Transactional Outbox Pattern
Directly publishing to Kafka inside an HTTP handler creates dual-write inconsistency (database write succeeds, Kafka publish fails, or vice-versa).
- **Solution**: The Order Service writes the domain state change (`orders` table) and the event payload (`outbox_events` table) within the **same local database transaction**.
- A dedicated asynchronous relay process polls unpublished events from `outbox_events`, delivers them to Kafka, and marks them as published upon broker acknowledgment.

### 6.2 Idempotent Event Consumers
Kafka guarantees **at-least-once** delivery. Network retries can cause duplicate messages.
- **Solution**: Consumers maintain a `processed_events` table with a composite primary key (`event_id`, `consumer_name`).
- Before processing an incoming message, the consumer checks if `event_id` was already recorded. If present, the message is acknowledged and skipped immediately.

### 6.3 Bounded Retries & Dead-Letter Queues (DLQ)
- Transient errors (e.g., database connection blips, temporary service unreachability) are retried with exponential backoff (e.g., 3 attempts at 1s, 2s, 4s).
- Non-transient or poisoned messages (e.g., malformed payloads, unrecoverable domain errors) are routed to a dedicated `dead-letter-queue` topic (`dlq-orders`, `dlq-payments`) for manual operator inspection and alert notification.

### 6.4 Concurrency Control in Inventory
To prevent overselling when multiple users purchase the last available units concurrently:
- **Pessimistic Locking**: `SELECT available_quantity FROM inventory WHERE product_id = :id FOR UPDATE;`
- Ensures serialization of stock decrement operations within PostgreSQL transactions, guaranteeing `available_quantity` never drops below zero.

### 6.5 Correlation IDs & Distributed Tracing
- An HTTP request header `X-Correlation-ID` is extracted or generated (UUIDv4) at the API Gateway.
- The ID is injected into:
  1. FastAPI `request.state.correlation_id` and logged in all JSON logs.
  2. Kafka event envelope `correlation_id` field.
  3. Downstream HTTP calls via `httpx` headers.

---

## 7. Infrastructure & Container Topology

```
+------------------------------------------------------------------------------------+
|                                Docker Compose Network                              |
|                                                                                    |
|  +-------------------+  +-------------------+  +-------------------+               |
|  |    auth-service   |  |  product-service  |  |    cart-service   | ... [Other   |
|  |     (port 8001)   |  |    (port 8002)    |  |     (port 8003)   |     Services]|
|  +---------+---------+  +---------+---------+  +---------+---------+               |
|            |                      |                      |                         |
|            +----------------------+----------------------+                         |
|                                   |                                                |
|         +-------------------------+-------------------------+                      |
|         v                                                   v                      |
|  +---------------+                                   +---------------+             |
|  | PostgreSQL 16 |                                   |    Redis 7    |             |
|  |  (port 5432)  |                                   |  (port 6379)  |             |
|  +---------------+                                   +---------------+             |
|                                                                                    |
|  +------------------------------------------------------------------------------+  |
|  | Apache Kafka (KRaft mode, port 9092) & Kafka UI (port 8080)                  |  |
|  +------------------------------------------------------------------------------+  |
+------------------------------------------------------------------------------------+
```

### 7.1 Local Container Stack
- **PostgreSQL 16**: Single container hosting multiple databases initialized on startup.
- **Redis 7**: Alpine-based in-memory store.
- **Apache Kafka**: KRaft mode (no Zookeeper requirement for modern, lightweight deployment).
- **Kafka UI**: Web interface on port 8080 for topic management, partition inspection, consumer lag tracking, and message browsing.
- **Microservices**: Python 3.11-slim containers, with shared code mounted/copied to `/app/shared`.

### 7.2 Health & Readiness Probes
Every microservice implements standard monitoring probes:
- `GET /health`: Basic liveness check returning `{"status": "ok", "service": "<name>"}`.
- `GET /ready`: Readiness probe verifying active database connectivity and Redis/Kafka broker availability.
