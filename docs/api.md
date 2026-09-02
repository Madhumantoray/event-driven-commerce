# API Reference

This document provides complete specification for all REST API endpoints across the **Event-Driven E-Commerce Platform**, including implemented services (Auth, Products) and planned services (Cart, Orders, Admin, Health).

---

## 1. Overview & Conventions

### 1.1 Base URLs
When running locally via Docker Compose, services are mapped to specific ports:

| Service | Base URL | Interactive Docs (Swagger UI) |
|---------|----------|-------------------------------|
| Auth Service | `http://localhost:8001` | `http://localhost:8001/docs` |
| Product Service | `http://localhost:8002` | `http://localhost:8002/docs` |
| Cart Service (planned) | `http://localhost:8003` | `http://localhost:8003/docs` |
| Order Service (planned) | `http://localhost:8004` | `http://localhost:8004/docs` |
| Payment Service (internal/planned) | `http://localhost:8005` | `http://localhost:8005/docs` |
| Inventory Service (internal/planned) | `http://localhost:8006` | `http://localhost:8006/docs` |
| Notification Service (internal/planned) | `http://localhost:8007` | `http://localhost:8007/docs` |

### 1.2 Authentication
Protected endpoints require a standard Bearer Token in the `Authorization` header:
```http
Authorization: Bearer <access_token>
```

### 1.3 Standard Error Format
All services return standardized error structures:
```json
{
  "detail": "Error message describing the validation or business failure",
  "error_code": "RESOURCE_NOT_FOUND",
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
}
```

---

## 2. Auth Service (`http://localhost:8001`)

### 2.1 Register User
Register a new customer account.

- **Endpoint**: `POST /auth/register`
- **Auth**: None (Public)
- **Status Code**: `201 Created`

#### Request Body
```json
{
  "email": "jane.doe@example.com",
  "password": "StrongPassword123!",
  "first_name": "Jane",
  "last_name": "Doe"
}
```

#### Response Body
```json
{
  "id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "email": "jane.doe@example.com",
  "first_name": "Jane",
  "last_name": "Doe",
  "role": "customer",
  "is_active": true,
  "created_at": "2026-08-26T14:30:00Z"
}
```

---

### 2.2 Login (Issue Tokens)
Authenticate with email and password to receive JWT tokens.

- **Endpoint**: `POST /auth/login`
- **Auth**: None (Public)
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "email": "jane.doe@example.com",
  "password": "StrongPassword123!"
}
```

#### Response Body
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "d98172ea-1fa4-48b7-8db1-968b613e5124",
  "token_type": "bearer",
  "expires_in": 1800
}
```

---

### 2.3 Refresh Token
Exchange a valid refresh token for a new access token.

- **Endpoint**: `POST /auth/refresh`
- **Auth**: None (Requires valid refresh token payload)
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "refresh_token": "d98172ea-1fa4-48b7-8db1-968b613e5124"
}
```

#### Response Body
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

---

### 2.4 Logout
Revoke the current active refresh token session.

- **Endpoint**: `POST /auth/logout`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "refresh_token": "d98172ea-1fa4-48b7-8db1-968b613e5124"
}
```

#### Response Body
```json
{
  "message": "Successfully logged out"
}
```

---

### 2.5 Get Current User Profile
Fetch identity and role information for the authenticated user.

- **Endpoint**: `GET /users/me`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "email": "jane.doe@example.com",
  "first_name": "Jane",
  "last_name": "Doe",
  "role": "customer",
  "is_active": true,
  "created_at": "2026-08-26T14:30:00Z"
}
```

---

## 3. Product Service (`http://localhost:8002`)

### 3.1 List Products
Retrieve paginated list of catalog products with optional filtering and search.

- **Endpoint**: `GET /products`
- **Auth**: None (Public)
- **Status Code**: `200 OK`
- **Query Parameters**:
  - `page` (int, default: 1)
  - `size` (int, default: 20, max: 100)
  - `category_id` (uuid, optional)
  - `search` (string, optional - searches name and description)
  - `min_price` (decimal, optional)
  - `max_price` (decimal, optional)

#### Response Body
```json
{
  "items": [
    {
      "id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "sku": "PROD-TECH-001",
      "name": "Wireless Noise-Canceling Headphones",
      "description": "High-fidelity audio with 30-hour battery life",
      "price": 199.99,
      "category_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
      "is_active": true,
      "created_at": "2026-08-26T12:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 20,
  "pages": 1
}
```

---

### 3.2 Get Product By ID
Fetch full details for a single product by UUID.

- **Endpoint**: `GET /products/{id}`
- **Auth**: None (Public)
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "id": "b10a2608-d3f2-498c-8be6-574f26b52814",
  "sku": "PROD-TECH-001",
  "name": "Wireless Noise-Canceling Headphones",
  "description": "High-fidelity audio with 30-hour battery life",
  "price": 199.99,
  "category_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
  "is_active": true,
  "created_at": "2026-08-26T12:00:00Z",
  "updated_at": "2026-08-26T12:00:00Z"
}
```

---

### 3.3 Create Product
Add a new item to the product catalog.

- **Endpoint**: `POST /products`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `201 Created`

#### Request Body
```json
{
  "sku": "PROD-TECH-002",
  "name": "Mechanical Gaming Keyboard",
  "description": "RGB mechanical keyboard with hot-swappable tactile switches",
  "price": 129.50,
  "category_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
  "is_active": true
}
```

#### Response Body
```json
{
  "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "sku": "PROD-TECH-002",
  "name": "Mechanical Gaming Keyboard",
  "description": "RGB mechanical keyboard with hot-swappable tactile switches",
  "price": 129.50,
  "category_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
  "is_active": true,
  "created_at": "2026-08-26T15:00:00Z"
}
```

---

### 3.4 Update Product
Update an existing product's catalog details or pricing.

- **Endpoint**: `PUT /products/{id}`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "name": "Mechanical Gaming Keyboard - RGB Edition",
  "description": "Upgraded hot-swappable mechanical switches with custom dampeners",
  "price": 139.99,
  "is_active": true
}
```

#### Response Body
```json
{
  "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "sku": "PROD-TECH-002",
  "name": "Mechanical Gaming Keyboard - RGB Edition",
  "description": "Upgraded hot-swappable mechanical switches with custom dampeners",
  "price": 139.99,
  "category_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
  "is_active": true,
  "updated_at": "2026-08-26T15:30:00Z"
}
```

---

### 3.5 Delete Product
Soft-delete or remove a product from active catalog listings.

- **Endpoint**: `DELETE /products/{id}`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `204 No Content`

---

### 3.6 List Categories
Get the hierarchy of all catalog categories.

- **Endpoint**: `GET /categories`
- **Auth**: None (Public)
- **Status Code**: `200 OK`

#### Response Body
```json
[
  {
    "id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
    "name": "Electronics",
    "slug": "electronics",
    "description": "Consumer electronics, audio, and computer peripherals",
    "parent_id": null
  }
]
```

---

### 3.7 Create Category
Create a new category node.

- **Endpoint**: `POST /categories`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `201 Created`

#### Request Body
```json
{
  "name": "Audio & Headphones",
  "slug": "audio-headphones",
  "description": "Headphones, speakers, and amplifiers",
  "parent_id": "c85d1e44-59b4-4e20-8023-fa58999335a1"
}
```

#### Response Body
```json
{
  "id": "e2a1b944-77a8-4221-a1b4-82fae38317e0",
  "name": "Audio & Headphones",
  "slug": "audio-headphones",
  "description": "Headphones, speakers, and amplifiers",
  "parent_id": "c85d1e44-59b4-4e20-8023-fa58999335a1",
  "created_at": "2026-08-26T15:45:00Z"
}
```

---

## 4. Cart Service (Planned - Port 8003)

### 4.1 Get Current User Cart
- **Endpoint**: `GET /cart`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "sku": "PROD-TECH-001",
      "name": "Wireless Noise-Canceling Headphones",
      "quantity": 2,
      "unit_price": 199.99,
      "subtotal": 399.98
    }
  ],
  "total_items": 2,
  "total_amount": 399.98,
  "updated_at": "2026-08-26T16:00:00Z"
}
```

---

### 4.2 Add Item to Cart
- **Endpoint**: `POST /cart/items`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
  "quantity": 1
}
```

---

### 4.3 Update Cart Item Quantity
- **Endpoint**: `PUT /cart/items/{product_id}`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "quantity": 3
}
```

---

### 4.4 Remove Item from Cart
- **Endpoint**: `DELETE /cart/items/{product_id}`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `204 No Content`

---

### 4.5 Clear Cart
- **Endpoint**: `DELETE /cart`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `204 No Content`

---

## 5. Order Service (Planned - Port 8004)

### 5.1 Create Order (Initiate Checkout)
Creates an order in `PENDING` state and commits an `OrderCreated` event to the transactional outbox table.

- **Endpoint**: `POST /orders`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `201 Created`

#### Request Body
```json
{
  "shipping_address": {
    "street": "123 Market Street",
    "city": "San Francisco",
    "state": "CA",
    "postal_code": "94105",
    "country": "USA"
  },
  "payment_method": {
    "type": "credit_card",
    "payment_token": "tok_mock_visa_4242"
  },
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "quantity": 1,
      "unit_price": 199.99
    }
  ]
}
```

#### Response Body
```json
{
  "id": "ord_88291048-2894-4d81-8931-102948102938",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "status": "PENDING",
  "total_amount": 199.99,
  "items": [
    {
      "id": "item_01928301-9283-4819-9182-829102938475",
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "quantity": 1,
      "unit_price": 199.99
    }
  ],
  "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "created_at": "2026-08-26T16:15:00Z"
}
```

---

### 5.2 List User Orders
- **Endpoint**: `GET /orders`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "items": [
    {
      "id": "ord_88291048-2894-4d81-8931-102948102938",
      "status": "CONFIRMED",
      "total_amount": 199.99,
      "created_at": "2026-08-26T16:15:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10
}
```

---

### 5.3 Get Order Details
- **Endpoint**: `GET /orders/{id}`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "id": "ord_88291048-2894-4d81-8931-102948102938",
  "user_id": "a5e84860-244a-4a25-b461-8f810e75ea8b",
  "status": "CONFIRMED",
  "total_amount": 199.99,
  "items": [
    {
      "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
      "quantity": 1,
      "unit_price": 199.99
    }
  ],
  "shipping_address": {
    "street": "123 Market Street",
    "city": "San Francisco",
    "state": "CA",
    "postal_code": "94105",
    "country": "USA"
  },
  "created_at": "2026-08-26T16:15:00Z",
  "updated_at": "2026-08-26T16:15:05Z"
}
```

---

### 5.4 Cancel Order
- **Endpoint**: `POST /orders/{id}/cancel`
- **Auth**: `Bearer <access_token>`
- **Status Code**: `200 OK`

#### Request Body
```json
{
  "reason": "Customer requested cancellation prior to shipment"
}
```

#### Response Body
```json
{
  "id": "ord_88291048-2894-4d81-8931-102948102938",
  "status": "CANCELLED",
  "cancellation_reason": "Customer requested cancellation prior to shipment",
  "updated_at": "2026-08-26T16:20:00Z"
}
```

---

## 6. Admin & Operational Endpoints (Planned)

### 6.1 Inspect Event Log
- **Endpoint**: `GET /admin/events`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `200 OK`
- **Query Parameters**: `topic` (string), `limit` (int, default: 50)

#### Response Body
```json
[
  {
    "event_id": "5f6f1c4e-60aa-43d9-95e2-63a232f059cb",
    "topic": "orders",
    "event_type": "OrderCreated",
    "correlation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "timestamp": "2026-08-26T16:15:01Z",
    "status": "PUBLISHED"
  }
]
```

---

### 6.2 Inspect Dead-Letter Queue (DLQ)
- **Endpoint**: `GET /admin/dlq`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `200 OK`

#### Response Body
```json
[
  {
    "dlq_id": "dlq_01928301-9283",
    "original_topic": "payments",
    "event_type": "ProcessPaymentCommand",
    "error_message": "Payment provider simulated gateway timeout after 3 retries",
    "failed_at": "2026-08-26T16:16:12Z",
    "payload": {
      "order_id": "ord_88291048-2894-4d81-8931-102948102938",
      "amount": 199.99
    }
  }
]
```

---

### 6.3 Global Inventory Status
- **Endpoint**: `GET /admin/inventory`
- **Auth**: `Bearer <access_token>` (Admin Role Required)
- **Status Code**: `200 OK`

#### Response Body
```json
[
  {
    "product_id": "b10a2608-d3f2-498c-8be6-574f26b52814",
    "sku": "PROD-TECH-001",
    "available_quantity": 48,
    "reserved_quantity": 2,
    "total_quantity": 50
  }
]
```

---

## 7. Health & Readiness Probes (All Services)

Every microservice exposes standardized liveness and readiness endpoints:

### 7.1 Liveness Probe
Verifies that the service process is up and accepting HTTP traffic.

- **Endpoint**: `GET /health`
- **Auth**: None (Public)
- **Status Code**: `200 OK`

#### Response Body
```json
{
  "status": "ok",
  "service": "auth-service",
  "version": "1.0.0"
}
```

---

### 7.2 Readiness Probe
Verifies connectivity to underlying dependencies (PostgreSQL database, Redis cache, Kafka broker).

- **Endpoint**: `GET /ready`
- **Auth**: None (Public)
- **Status Code**: `200 OK` (or `503 Service Unavailable` if dependencies fail)

#### Response Body
```json
{
  "status": "ready",
  "service": "auth-service",
  "checks": {
    "database": "connected",
    "redis": "connected"
  }
}
```
