# Event-Driven E-Commerce Platform

[![CI](https://github.com/Madhumantoray/event-driven-commerce/actions/workflows/ci.yml/badge.svg)](https://github.com/Madhumantoray/event-driven-commerce/actions/workflows/ci.yml)

A production-style microservices e-commerce backend built with **FastAPI**, **PostgreSQL**, **Redis**, **Apache Kafka**, and **Docker**.

## Project Overview

This project implements a distributed event-driven backend platform tailored for e-commerce. It uses synchronous REST APIs for request-response interactions and Kafka for asynchronous workflows and domain events, solving realistic failure and consistency problems like idempotency, concurrent inventory reservations, and distributed workflows.

## Architecture

```text
                         Next.js Client
                               |
                               v
                        +----------------+
                        |   API Gateway  |
                        +--------+-------+
                                 |
              +------------------+------------------+
              |                  |                  |
              v                  v                  v
        +-----------+      +-----------+      +-----------+
        | Auth/User |      |  Product  |      |   Cart    |
        |  Service  |      |  Service  |      |  Service  |
        +-----------+      +-----------+      +-----------+
                                 |
                                 v
                          +--------------+
                          | Order Service|
                          +------+-------+
                                 |
                                 v
                          +--------------+
                          |    Kafka     |
                          +------+-------+
                                 |
               +-----------------+------------------+
               |                 |                  |
               v                 v                  v
        +-------------+   +-------------+   +-------------+
        |  Payment    |   | Inventory   |   |Notification |
        |  Service    |   |  Service    |   |  Service    |
        +-------------+   +-------------+   +-------------+
               |                 |                  |
               +-----------------+------------------+
                                 |
                      +-----------------------+
                      | PostgreSQL + Redis    |
                      +-----------------------+
```

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend Framework | FastAPI (Python 3.11) |
| Database | PostgreSQL 16 |
| Cache / Rate Limiting | Redis 7 |
| Event Streaming | Apache Kafka |
| ORM | SQLAlchemy 2.0 (async) |
| Migrations | Alembic |
| Containerization | Docker & Docker Compose |
| Frontend | Next.js |

## Services

Each service maintains its own isolated PostgreSQL database.

| Service | Port | Database | Description |
|---------|------|----------|-------------|
| API Gateway | 8000 | - | Central routing, rate limiting |
| Auth Service | 8001 | auth_db | Registration, login, JWT, RBAC |
| Product Service | 8002 | product_db | Catalog, CRUD, search, categories |
| Cart Service | 8003 | cart_db | Cart state and operations |
| Order Service | 8004 | order_db | Checkout, order state machine |
| Payment Service | 8005 | payment_db | Payment simulation |
| Inventory Service | 8006 | inventory_db | Stock reservation/release |
| Notification Service| 8007 | notification_db | Email/SMS/in-app simulation |
| Kafka UI | 8080 | - | Event stream inspection |
| Frontend | 3000 | - | Next.js Customer/Admin UI |

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Git

### Setup

1. Clone the repository:
```bash
git clone https://github.com/Madhumantoray/event-driven-commerce.git
cd event-driven-commerce
```

2. Copy environment file:
```bash
cp .env.example .env
```

3. Start all services:
```bash
docker compose up --build
```

4. Verify services are running (Wait for them to report "ready"):
```bash
curl http://localhost:8001/ready
curl http://localhost:8002/ready
```

5. Access Interfaces:
- Frontend UI: http://localhost:3000
- API Docs (Auth): http://localhost:8000/auth/docs
- API Docs (Orders): http://localhost:8000/orders/docs
- Kafka UI: http://localhost:8080

## REST API Endpoints

### Auth
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/refresh`
- `POST /auth/logout`

### User
- `GET /users/me`

### Products
- `GET /products`
- `GET /products/{id}`
- `POST /products`
- `PUT /products/{id}`
- `DELETE /products/{id}`

### Cart
- `GET /cart`
- `POST /cart/items`
- `PUT /cart/items/{product_id}`
- `DELETE /cart/items/{product_id}`

### Orders
- `POST /orders`
- `GET /orders`
- `GET /orders/{id}`
- `POST /orders/{id}/cancel`

### Admin / Operational
- `GET /admin/events`
- `GET /admin/dlq`
- `GET /admin/inventory`
- `GET /health`
- `GET /ready`

## Kafka Event Model

| Topic | Representative Events | Primary Consumers |
|-------|-----------------------|-------------------|
| `orders` | OrderCreated, OrderCancelled, OrderConfirmed | Payment, Inventory, Notification |
| `payments` | PaymentSucceeded, PaymentFailed, PaymentTimedOut | Order, Notification |
| `inventory` | InventoryReserved, InventoryReservationFailed, InventoryReleased | Order, Notification |
| `notifications` | NotificationRequested | Notification service |
| `dead-letter-queue` | DeadLetterEvent | Notification Service (DLQ handler) |

## Reliability Patterns Implemented

- **Idempotency**: Using `processed_events` table and checking `event_id` to prevent duplicate processing.
- **Retries & DLQ**: Kafka consumers have bounded retries with backoff. Exhausted retries go to a dedicated dead-letter topic.
- **Outbox Pattern**: `outbox_events` table combined with a publisher loop ensures reliable DB-to-event handoff.
- **Correlation IDs**: Passed via headers (`X-Correlation-ID`) and injected into logs and event payloads for cross-service tracing.
- **Concurrency Control**: `SELECT FOR UPDATE` is used to prevent inventory race conditions during stock reservation.
- **Timeouts & Rate Limiting**: Redis is used to rate limit requests like login and checkout.

## Design Notes

Where the reliability patterns live in the code:

- **Idempotent consumers:** `services/shared/idempotency.py` provides `already_processed` / `mark_processed`, keyed on `(event_id, consumer)` in each service's `processed_events` table. Consumers such as `services/inventory-service/app/consumers.py` check it before handling an event. Covered by `tests/test_idempotency.py`.
- **Inventory under concurrency:** the inventory consumer locks the stock row with `SELECT ... FOR UPDATE` (`with_for_update()` in `_lock_row`) before reserving, so concurrent reservations for the same product serialise. Business rules are in `services/shared/inventory_rules.py` (`tests/test_inventory_rules.py`).
- **Outbox:** state changes and the event to publish are written in the same database transaction, and a background loop (`run_outbox_loop` in `services/shared/outbox.py`) publishes pending rows to Kafka. Topic routing is in `EVENT_TOPIC_MAP` (`tests/test_outbox.py`).
- **Dead-letter queue:** `send_to_dlq` in `services/shared/kafka.py` publishes events whose retries are exhausted to the dead-letter topic.
- **Order lifecycle:** `services/shared/order_state.py` (`tests/test_order_state.py`).

Further docs: `docs/architecture.md`, `docs/api.md`, `docs/event-schemas.md`.

## Redis Usage

- **Product Cache**: Cache-aside with TTL. Cleared upon product update.
- **Cart Acceleration**: Fast read/write for ephemeral cart state.
- **Rate Limiting**: Sliding window counters with TTL per endpoint/identity.

## Testing Strategy

- **Unit tests**: Pure business logic (e.g., inventory calculation rules, order state machine transitions).
- **Integration tests**: End-to-end event flow contracts (OrderCreated -> Payment -> Inventory) and DLQ/Idempotency verification.
- *Out of Scope*: Full frontend browser automation (Cypress/Playwright). The emphasis is on backend distributed logic.

Run them with:

```bash
pip install flake8 pytest pytest-asyncio pydantic pydantic-settings SQLAlchemy PyJWT aiokafka bcrypt python-json-logger aiosqlite greenlet
PYTHONPATH=services pytest tests/ -v
```

GitHub Actions runs the same suite on every push, after a flake8 pass and a Docker image build.

## Project Structure

```text
ecommerce-platform/
├── services/
│   ├── shared/              # Config, DB, logging, security, outbox, events
│   ├── auth-service/        # Authentication & JWT
│   ├── product-service/     # Product catalog
│   ├── cart-service/        # Shopping cart (Redis)
│   ├── order-service/       # Order orchestration
│   ├── payment-service/     # Payment event producer
│   ├── inventory-service/   # Stock reservation logic
│   └── notification-service/# Notifications & DLQ handler
├── gateway/                 # API Gateway (Routing/CORS)
├── frontend/                # Next.js UI (Customer/Admin)
├── infrastructure/          # Postgres init scripts
├── docs/                    # Sequence diagrams, API specs
├── tests/                   # Pytest suite
├── .github/workflows/       # CI/CD pipeline
├── docker-compose.yml       # Full local stack setup
└── .env.example             # Environment template
```

## Implementation Roadmap

- [x] Phase 1: Foundation (repo, environment, DB schema, service templates)
- [x] Phase 2: Core REST (Auth, products, cart, orders)
- [x] Phase 3: Redis (Product cache, cart acceleration, rate limiting)
- [x] Phase 4: Kafka (Topics, producers, consumers, event contracts)
- [x] Phase 5: Business workflow (Payment, inventory, notification)
- [x] Phase 6: Reliability (Idempotency, retries, DLQ, outbox, concurrency)
- [x] Phase 7: Production hardening (Security, testing, gateway, observability)
- [x] Phase 8: Delivery (Docker, CI/CD, deployment, docs)

## License

This project is intended for educational and portfolio purposes.
