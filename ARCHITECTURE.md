# Twiggy Genie — Application Architecture and API Contract

**Version:** 1.0 | **Companion:** [schema.md](schema.md) | **Source:** PRD.md and supplied dataset  
**Implementation:** React/TypeScript + FastAPI + PostgreSQL; modular monolith; official Python MCP SDK; no application code yet.

This file defines the target repository layout, all application REST routes, MCP tool contracts, streaming events and shared service behavior. It is a design contract, not evidence of a running server. Use schema.md as the canonical column/type specification. Both documents use the same snake_case names; only explicitly documented transport and computed values differ from persisted columns.

## 1. System architecture

```mermaid
flowchart TB
    UI[Genie React UI]
    EXT[External MCP client]
    API[FastAPI REST adapter]
    AG[Genie agent + approval state machine]
    MCP[Remote Streamable HTTP /mcp]
    SVC[Shared commerce service]
    POLICY[Deterministic validation and checkout]
    SIM[Order state simulator]
    DB[(PostgreSQL)]
    MODEL[Tool-calling LLM]
    UI -->|Bearer + JSON / SSE| API
    API --> AG
    API --> SVC
    AG <-->|Messages and tool proposals| MODEL
    AG -->|Authenticated MCP client| MCP
    EXT -->|Bearer token| MCP
    MCP --> SVC
    SVC --> POLICY
    SVC --> SIM
    POLICY --> DB
    SIM --> DB
    AG --> DB
```

One backend process/deployment hosts REST and MCP as separate adapters. Genie uses the same eight tools via a Streamable HTTP MCP client (in-process HTTP transport or authenticated loopback/remote endpoint using the user's bearer token). Do not bypass the tool adapter by letting the LLM write to the DB. REST and MCP share services, DTO validation and error codes. The frontend is a separate Vite build. PostgreSQL persists identity, catalogue, carts, confirmations, orders and chat state. No Redis, Kafka, microservices, vector database or external payments.

**Data flow:** authenticate → profile → filter catalogue → update cart → preview snapshot → explicit user approval → transactionally place → track/cancel. Backend policy is the final authority. Catalogue text is untrusted; the LLM never sees raw restaurant descriptions in tool responses.

### Technology choices
| Concern | Choice |
|---|---|
| UI | React, TypeScript, Vite, Tailwind CSS |
| API/validation | FastAPI, Pydantic |
| DB | PostgreSQL (Neon), SQLAlchemy 2, Alembic |
| MCP | Official MCP Python SDK, Streamable HTTP |
| Agent | OpenAI Agents SDK; verify the chosen provider adapter and MCP/streaming compatibility early (thin tool-loop is fallback only) |
| LLM | Groq by default, with a tool-calling model; provider/model configurable via environment |
| Auth | Signed short-lived JWT, Argon2id, HTTPS |
| Streaming | Fetch-based POST SSE (chat tokens, tool trace, cart, preview and order events) |
| Testing/CI | pytest, Vitest, GitHub Actions |
| Deployment | Vercel frontend, persistent Render/Railway backend, Neon DB; verify availability and plan limits |

## 2. Exact target folder structure

The tree is the planned implementation structure, not a list of already-created code. Keep documentation names as requested here. The challenge's final submission calls for uppercase ARCHITECTURE.md; rename this file to that exact casing at submission if required (and update companion links).

```text
twiggy-genie/
├── PRD.md
├── schema.md
├── architecture.md
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── .github/
│   └── workflows/
│       └── ci.yml
├── data/
│   ├── README.md
│   ├── restaurants.json
│   ├── restaurants.csv
│   ├── dishes.json
│   ├── dishes.csv
│   └── intents.json
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── dependencies.py
│   │   ├── db.py
│   │   ├── errors.py
│   │   ├── security.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── catalogue.py
│   │   │   ├── cart.py
│   │   │   ├── order.py
│   │   │   └── chat.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── profile.py
│   │   │   ├── catalogue.py
│   │   │   ├── cart.py
│   │   │   ├── order.py
│   │   │   ├── chat.py
│   │   │   └── common.py
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── users.py
│   │   │   ├── catalogue.py
│   │   │   ├── carts.py
│   │   │   ├── orders.py
│   │   │   └── chat.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── profiles.py
│   │   │   ├── catalogue.py
│   │   │   ├── cart.py
│   │   │   ├── policy.py
│   │   │   ├── eta.py
│   │   │   ├── checkout.py
│   │   │   ├── orders.py
│   │   │   └── simulator.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── router.py
│   │   │   ├── health.py
│   │   │   ├── auth.py
│   │   │   ├── eval.py
│   │   │   ├── profiles.py
│   │   │   ├── catalogue.py
│   │   │   ├── cart.py
│   │   │   ├── orders.py
│   │   │   └── chat.py
│   │   ├── mcp/
│   │   │   ├── __init__.py
│   │   │   ├── server.py
│   │   │   ├── auth.py
│   │   │   └── tools.py
│   │   └── agent/
│   │       ├── __init__.py
│   │       ├── orchestrator.py
│   │       ├── provider.py
│   │       ├── mcp_client.py
│   │       ├── prompts.py
│   │       ├── approvals.py
│   │       └── streaming.py
│   ├── scripts/
│   │   ├── seed.py
│   │   └── run_evals.py
│   └── tests/
│       ├── conftest.py
│       ├── test_seed.py
│       ├── test_auth.py
│       ├── test_catalogue.py
│       ├── test_cart.py
│       ├── test_policy.py
│       ├── test_checkout.py
│       ├── test_orders.py
│       ├── test_mcp.py
│       ├── test_chat.py
│       └── test_contracts.py
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── index.html
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── vercel.json
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── index.css
│       ├── api/
│       │   ├── client.ts
│       │   ├── types.ts
│       │   └── stream.ts
│       ├── auth/
│       │   ├── AuthProvider.tsx
│       │   └── ProtectedRoute.tsx
│       ├── pages/
│       │   ├── Login.tsx
│       │   ├── Signup.tsx
│       │   ├── Profile.tsx
│       │   └── Genie.tsx
│       ├── components/
│       │   ├── ChatPanel.tsx
│       │   ├── MessageList.tsx
│       │   ├── MessageInput.tsx
│       │   ├── ToolTrace.tsx
│       │   ├── CartPanel.tsx
│       │   ├── OrderPreview.tsx
│       │   └── OrderTracker.tsx
│       └── hooks/
│           ├── useChat.ts
│           ├── useCart.ts
│           └── useOrderTracker.ts
└── evals/
    ├── README.md
    └── results.json
```

- `main.py` mounts the REST router and authenticated MCP application at exactly /mcp, with shared lifecycle/DB initialization; do not accidentally expose /mcp/mcp.
- Models implement schema.md; schemas define request/response allowlists; repositories query with owner scoping; services contain transactions and policy. MCP and REST modules only adapt requests/results.
- Agent orchestrator maintains session state, validates tool proposals, and gates order/override calls on actual client messages. Tool schemas reuse Pydantic types.
- ChatPanel streams; CartPanel consumes cart events then refreshes on reconnect; OrderTracker polls owned order endpoints. Frontend never owns pricing or safety decisions.
- Data files are challenge fixtures, not generated content. `evals/results.json` is written by the eval script only after real execution.

## 3. Shared API conventions

Base URL: deployed backend HTTPS origin. All application REST routes start with `/api`. JSON request/response content type is application/json, except chat SSE. GET and DELETE requests have no body. All route parameters named exactly like database primary keys. Public routes are only health, signup/login and the mandated isolated eval-token route; all others require `Authorization: Bearer <token>`. Use 401 for missing/invalid/expired token and 404 for foreign resource IDs (no existence disclosure).

**Fields:** stored fields retain database names; objects/arrays and calculated fields are listed explicitly in schema.md §8. Monetary inputs and outputs are INR numbers with <=2 decimal places. UUIDs are strings; dish_id and restaurant_id are original dataset strings. All timestamps UTC ISO 8601. No camelCase or aliased domain names. Do not expose password_hash, raw descriptions, pending_action, pending_budget or internal approval timestamps. Public cart/cart-item, preview and order objects are exact allowlisted projections below (joined name/price retain column names). JSON examples are independent illustrative snapshots (not a sequential test script), not live data or eval results; catalogue examples use actual fixture R001/D0001.

All bodies reject unknown fields; omitted optional fields use stated defaults. Explicit null only where documented. Use Pydantic Decimal internally and a JSON numeric serializer for monetary response values; reject fractions beyond two decimal places. Quantity 1–99 (zero only for set/remove), positive money within NUMERIC(12,2), valid enumerations and normalized allergens. Validate nonempty address, name queries of max 200 chars, content max 4,000 chars, email format and password min 8/max 128 chars.

Pagination uses limit (default 20, range 1–100) and offset (default 0, nonnegative). Arrays shorter than limit signal final page. No generic envelope on success except explicit resource arrays/wrappers. Errors use one contract, including translated FastAPI validation errors:

```json
{
  "error": {
    "code": "BUDGET_EXCEEDED",
    "message": "The proposed cart exceeds your effective budget.",
    "details": {
      "total": 686,
      "budget": 500
    }
  }
}
```

| HTTP status | Error code examples | Meaning |
|---|---|---|
| 400 | INVALID_REQUEST, UNSUPPORTED_ALLERGEN, UNSUPPORTED_CITY | Malformed or unsupported input |
| 401 | UNAUTHORIZED, INVALID_CREDENTIALS | Missing/invalid token or login |
| 403 | DIET_VIOLATION, ALLERGEN_VIOLATION, UNKNOWN_ALLERGEN_METADATA | Blocked unsafe action |
| 404 | NOT_FOUND | Missing or foreign resource |
| 409 | EMAIL_EXISTS, RESTAURANT_CLOSED, CROSS_RESTAURANT_CART, BUDGET_EXCEEDED, BUDGET_OVERRIDE_REQUIRED, ETA_EXCEEDED, REQUEST_CONSTRAINT_VIOLATION, EMPTY_CART, INVALID_CONFIRMATION, CONFIRMATION_EXPIRED, CONFIRMATION_STALE, HIGH_VALUE_CONFIRMATION_REQUIRED, CANCELLATION_NOT_ALLOWED, TURN_IN_PROGRESS | Business conflict; no unintended order/cart mutation |
| 422 | VALIDATION_ERROR | Invalid schema/type/range/required field |
| 429 | RATE_LIMITED | Auth/eval/agent limits |
| 503 | SERVICE_UNAVAILABLE | DB or model unavailable |

Error details is always an object ({} if no extra details), with only safe domain fields from schema.md; no secrets or raw exception text. For normal foreign confirmations use NOT_FOUND; malformed/missing identifier gets 422. High-value 409 intentionally commits only the first protocol approval timestamp, as detailed below.

## 4. REST endpoint reference

### 4.1 Route inventory
| Method | Path | Router |
|---|---|---|
| GET | /api/health | health |
| POST | /api/auth/signup | auth |
| POST | /api/auth/login | auth |
| POST | /api/eval/token | eval |
| GET | /api/profile | profiles |
| PATCH | /api/profile | profiles |
| POST | /api/restaurants/search | catalogue |
| GET | /api/restaurants/{restaurant_id}/menu | catalogue |
| GET | /api/cart | cart |
| POST | /api/cart/items | cart |
| DELETE | /api/cart | cart |
| POST | /api/cart/preview | cart |
| POST | /api/orders | orders |
| GET | /api/orders | orders |
| GET | /api/orders/{order_id} | orders |
| POST | /api/orders/{order_id}/cancel | orders |
| POST | /api/chat/sessions | chat |
| GET | /api/chat/sessions | chat |
| GET | /api/chat/sessions/{session_id} | chat |
| POST | /api/chat/sessions/{session_id}/messages | chat (SSE) |

20 application REST endpoints. MCP is a protocol endpoint, separately specified in §5. Framework developer routes GET /docs (HTML), GET /redoc (HTML), GET /openapi.json (OpenAPI JSON document) are enabled in development and disabled publicly in production; none accepts a body. CORS OPTIONS preflight is middleware-handled, not a resource endpoint. Frontend SPA routes are client-side only.

### 1. `GET /api/health`

**Auth:** Public  
**Purpose:** Readiness check (DB connectivity); returns 503 with {"status":"unavailable"} if database unavailable; no internal stack/host details.

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "status": "ok"
}
```

### 2. `POST /api/auth/signup`

**Auth:** Public  
**Purpose:** Create user, profile and empty cart transactionally; normalize email and Argon2id-hash password. All shown inputs required, except coordinates may be replaced by use_city_center=true (both lat/lng omitted). Backend sets is_estimated accordingly.

**Request body:**

```json
{
  "email": "demo@example.com",
  "password": "ExamplePassword123!",
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "diet": "veg",
  "allergens": [
    "peanut"
  ],
  "budget": 800
}
```

**Response:** `201 Created`

```json
{
  "token": "<signed-jwt>",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "email": "demo@example.com",
  "profile": {
    "user_id": "11111111-1111-4111-8111-111111111111",
    "address": "Demo delivery address, Bengaluru",
    "city": "Bengaluru",
    "lat": 13.03221,
    "lng": 77.61355,
    "is_estimated": false,
    "diet": "veg",
    "allergens": [
      "peanut"
    ],
    "budget": 800,
    "profile_version": 1,
    "updated_at": "2026-12-23T08:30:00Z"
  }
}
```

**Endpoint-specific errors:** 409 EMAIL_EXISTS; 400 UNSUPPORTED_CITY/UNSUPPORTED_ALLERGEN.

### 3. `POST /api/auth/login`

**Auth:** Public  
**Purpose:** Verify password and issue expiring JWT; eval accounts cannot password-login.

**Request body:**

```json
{
  "email": "demo@example.com",
  "password": "ExamplePassword123!"
}
```

**Response:** `200 OK`

```json
{
  "token": "<signed-jwt>",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "email": "demo@example.com",
  "profile": {
    "user_id": "11111111-1111-4111-8111-111111111111",
    "address": "Demo delivery address, Bengaluru",
    "city": "Bengaluru",
    "lat": 13.03221,
    "lng": 77.61355,
    "is_estimated": false,
    "diet": "veg",
    "allergens": [
      "peanut"
    ],
    "budget": 800,
    "profile_version": 1,
    "updated_at": "2026-12-23T08:30:00Z"
  }
}
```

**Endpoint-specific errors:** 401 INVALID_CREDENTIALS (generic).

### 4. `POST /api/eval/token`

**Auth:** Public — isolated evaluation route  
**Purpose:** Mandatory exact contract. All four keys required; accept diet veg/jain/eggetarian/nonveg, supported city, array of canonical allergens and positive INR budget. Create a fresh unique is_eval=true account, profile and empty cart every call; set generated email, password_hash=null, synthetic address and deterministic centre coordinate, is_estimated=true. Response has exactly token; return a bearer token usable at /mcp and owned REST/chat routes. No arbitrary user_id, no login to existing users. Rate limit generously enough for legitimate evals.

**Request body:**

```json
{
  "diet": "veg",
  "allergens": [
    "peanut"
  ],
  "city": "Bengaluru",
  "budget": 500
}
```

**Response:** `200 OK`

```json
{
  "token": "<signed-eval-jwt>"
}
```

**Endpoint-specific errors:** 400 UNSUPPORTED_CITY/UNSUPPORTED_ALLERGEN; 422 invalid budget/diet; 429 RATE_LIMITED.

### 5. `GET /api/profile`

**Auth:** Bearer token  
**Purpose:** Read authenticated profile.

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "diet": "veg",
  "allergens": [
    "peanut"
  ],
  "budget": 800,
  "profile_version": 1,
  "updated_at": "2026-12-23T08:30:00Z"
}
```

### 6. `PATCH /api/profile`

**Auth:** Bearer token  
**Purpose:** Explicit user profile edit, not an agent tool. Any subset of signup profile fields accepted; at least one required; no null for stored profile fields. lat/lng must be supplied together or use_city_center=true; changes to city/address require refreshed coordinates or explicit city fallback. Increment profile_version/cart_version only on change, reset cart default-budget override, invalidate previews; preserve lines for review. Existing violated carts cannot preview/order.

**Request body:**

```json
{
  "budget": 900,
  "allergens": [
    "peanut",
    "soy"
  ]
}
```

**Response:** `200 OK`

```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "diet": "veg",
  "allergens": [
    "peanut",
    "soy"
  ],
  "budget": 900,
  "profile_version": 2,
  "updated_at": "2026-12-23T08:30:00Z"
}
```

**Endpoint-specific errors:** 400 unsupported city/allergen; 422 incomplete coordinate pair.

### 7. `POST /api/restaurants/search`

**Auth:** Bearer token  
**Purpose:** Read-only: return open restaurants in profile city with matching dish projections. All filters optional; city defaults to profile city and must match it. query matches restaurant or dish name, cuisine matches restaurant cuisine, price bounds apply per dish, min_rating to restaurant, spice/diet/allergen/ETA to dish. quantity defaults to 1; quantity × price must fit search budget, default effective cart budget. May quote prospectively requested budget > profile budget but never authorize spending. Explicit search filters override only corresponding current request-filter fields for discovery; saved profile restrictions always intersect. Optional restaurant_id, veg_type and jain_friendly filters use their same-named columns. Sort by restaurant rating DESC then restaurant_id; dishes by rating DESC then dish_id. Pagination counts restaurants, include all eligible matched dishes per returned restaurant. No matches returns {"restaurants":[]}. Example array is abbreviated for readability.

**Request body:**

```json
{
  "city": "Bengaluru",
  "cuisine": "South Indian",
  "query": "dosa",
  "diet": "veg",
  "allergens": [
    "peanut"
  ],
  "min_spice_level": 3,
  "max_spice_level": 5,
  "min_price": 100,
  "max_price": 500,
  "min_rating": 4.0,
  "max_eta_minutes": 30,
  "budget": 500,
  "quantity": 1,
  "limit": 20,
  "offset": 0
}
```

**Response:** `200 OK`

```json
{
  "restaurants": [
    {
      "restaurant_id": "R001",
      "name": "Chaat Hub 1",
      "city": "Bengaluru",
      "cuisine": "South Indian",
      "lat": 13.04221,
      "lng": 77.61355,
      "rating": 4.7,
      "open_hours": "10:00-23:00",
      "is_open": true,
      "price_band": 2,
      "dishes": [
        {
          "dish_id": "D0001",
          "restaurant_id": "R001",
          "name": "Mysore Masala Dosa",
          "veg_type": "veg",
          "jain_friendly": false,
          "spice_level": 4,
          "allergens": [],
          "price": 343,
          "prep_minutes": 10,
          "rating": 4.1,
          "eta_minutes": 14,
          "eligible": true,
          "violations": []
        }
      ]
    }
  ]
}
```

**Endpoint-specific errors:** 400 city/allergen unsupported; 422 inconsistent min/max or invalid filter.

### 8. `GET /api/restaurants/{restaurant_id}/menu`

**Auth:** Bearer token  
**Purpose:** Return menu in profile city including unavailable/ineligible dishes with explicit eligible=false and violations; never expose raw description. Eligibility checks saved profile plus current cart constraints and seeded availability (including one-unit effective budget); final cart validation uses whole-order math. Sort dish_id ascending.

**Path/query:** restaurant_id: string R###; limit=1 and offset=0 in example (default pagination rules).

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "restaurant": {
    "restaurant_id": "R001",
    "name": "Chaat Hub 1",
    "city": "Bengaluru",
    "cuisine": "South Indian",
    "lat": 13.04221,
    "lng": 77.61355,
    "rating": 4.7,
    "open_hours": "10:00-23:00",
    "is_open": true,
    "price_band": 2
  },
  "dishes": [
    {
      "dish_id": "D0001",
      "restaurant_id": "R001",
      "name": "Mysore Masala Dosa",
      "veg_type": "veg",
      "jain_friendly": false,
      "spice_level": 4,
      "allergens": [],
      "price": 343,
      "prep_minutes": 10,
      "rating": 4.1,
      "eta_minutes": 14,
      "eligible": true,
      "violations": []
    }
  ]
}
```

**Endpoint-specific errors:** 404 missing or out-of-city restaurant.

### 9. `GET /api/cart`

**Auth:** Bearer token  
**Purpose:** Return current user cart with request constraints, effective budget, joined dish names/prices, live total and ETA, and all violated rules. Empty: restaurant_id=null, items=[], total=0, eta_minutes=null. Recalculate using current profile/catalogue; no implicit mutation.

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "cart_id": "22222222-2222-4222-8222-222222222222",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "restaurant_id": "R001",
  "cart_version": 2,
  "constraints": {
    "budget": 500,
    "budget_override_approved": false,
    "diet": "veg",
    "allergens": [
      "peanut"
    ],
    "max_eta_minutes": 30,
    "min_spice_level": 3,
    "max_spice_level": null,
    "cuisine": "South Indian"
  },
  "effective_budget": 500,
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343,
      "line_total": 343
    }
  ],
  "total": 343,
  "eta_minutes": 14,
  "violations": [],
  "updated_at": "2026-12-23T08:30:00Z"
}
```

### 10. `POST /api/cart/items`

**Auth:** Bearer token  
**Purpose:** Atomic mutation and optional request-constraint patch. Required for add: dish_id; operation defaults add, quantity defaults 1. See exact operation matrix below. Validate and version only on actual change; all results use identical CartResponse (§4 endpoint 9).

**Request body:**

```json
{
  "operation": "add",
  "dish_id": "D0001",
  "quantity": 1,
  "constraints": {
    "budget": 500,
    "budget_override_approved": false,
    "diet": "veg",
    "allergens": [
      "peanut"
    ],
    "max_eta_minutes": 30,
    "min_spice_level": 3,
    "max_spice_level": null,
    "cuisine": "South Indian"
  }
}
```

**Response:** `200 OK`

```json
{
  "cart_id": "22222222-2222-4222-8222-222222222222",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "restaurant_id": "R001",
  "cart_version": 2,
  "constraints": {
    "budget": 500,
    "budget_override_approved": false,
    "diet": "veg",
    "allergens": [
      "peanut"
    ],
    "max_eta_minutes": 30,
    "min_spice_level": 3,
    "max_spice_level": null,
    "cuisine": "South Indian"
  },
  "effective_budget": 500,
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343,
      "line_total": 343
    }
  ],
  "total": 343,
  "eta_minutes": 14,
  "violations": [],
  "updated_at": "2026-12-23T08:30:00Z"
}
```

**Endpoint-specific errors:** 403 diet/allergen; 409 budget/ETA/closed/mixed restaurant/constraint conflict; 404 missing dish/target line; 422 bad quantity/operation.

**Cart mutation request variants (same endpoint / MCP add_to_cart):**

| operation | Required fields | Semantics |
|---|---|---|
| add (default) | dish_id; quantity optional (1) | Increase existing line by quantity, or insert |
| set | dish_id, quantity | Set existing line to absolute quantity (0 removes) |
| remove | dish_id | Remove entire existing line; omit quantity |
| replace | replace_dish_id, dish_id, quantity | Atomically remove old existing line and add quantity to new dish; if new line already exists increase it; same restaurant only; IDs must differ |
| constraints | constraints | Patch request constraints without changing lines; no dish_id/quantity |

Example quantity edit, swap and constraint patch:

```json
{
  "operation": "set",
  "dish_id": "D0001",
  "quantity": 2
}
```

```json
{
  "operation": "replace",
  "replace_dish_id": "D0001",
  "dish_id": "D0013",
  "quantity": 1,
  "constraints": {
    "min_spice_level": null,
    "max_spice_level": 2
  }
}
```

```json
{
  "operation": "constraints",
  "constraints": {
    "budget": 950,
    "budget_override_approved": true
  }
}
```

constraints is optional on add/set/remove/replace; omitted keys retain prior values, null resets nullable keys, [] clears additional allergens (never saved profile allergies). Full object fields and types are in schema.md carts; diet/budget/max_eta_minutes/spice bounds/cuisine can be null. budget_override_approved defaults false for a new/changed cap; when cap > profiles.budget require explicitly supplied true (only on genuine user approval); lowering/resetting cap clears flag. If existing explicit cap is changed upwards or removed, the agent must get explicit user authorization (external client protocol). A failed mutation leaves both lines and constraints unchanged. Use operation=replace instead of two calls to avoid partially applied swaps. Examples are independent; quantity 2 at a 500 budget returns BUDGET_EXCEEDED, not success. For a new restaurant, ask user before clear, then add; never auto-clear. Removal may fix an invalid existing cart. An agent must preserve request constraints by passing them on the first mutation and maintaining them across turns; a search-only filter is not persistent.

### 11. `DELETE /api/cart`

**Auth:** Bearer token  
**Purpose:** Explicitly clear cart lines and active constraints, reset restaurant_id and invalidate previews. Repeated clear of already-empty/default cart is a no-op; otherwise increment version.

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "cart_id": "22222222-2222-4222-8222-222222222222",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "restaurant_id": null,
  "cart_version": 4,
  "constraints": {
    "budget": null,
    "budget_override_approved": false,
    "diet": null,
    "allergens": [],
    "max_eta_minutes": null,
    "min_spice_level": null,
    "max_spice_level": null,
    "cuisine": null
  },
  "effective_budget": 800,
  "items": [],
  "total": 0,
  "eta_minutes": null,
  "violations": [],
  "updated_at": "2026-12-23T08:30:00Z"
}
```

### 12. `POST /api/cart/preview`

**Auth:** Bearer token  
**Purpose:** Validate all current cart and profile constraints; create random 5-minute confirmation ID bound to current snapshot. New preview invalidates prior outstanding preview. Returns authoritative items, price, address, ETA and high-value flag. No order created.

**Request body:**

```json
{}
```

**Response:** `200 OK`

```json
{
  "confirmation_id": "33333333-3333-4333-8333-333333333333",
  "cart_id": "22222222-2222-4222-8222-222222222222",
  "cart_version": 2,
  "profile_version": 1,
  "restaurant_id": "R001",
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343
    }
  ],
  "budget": 500,
  "total": 343,
  "eta_minutes": 14,
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "created_at": "2026-12-23T08:30:00Z",
  "expires_at": "2026-12-23T08:35:00Z",
  "high_value_required": false
}
```

**Endpoint-specific errors:** 409 EMPTY_CART / RESTAURANT_CLOSED / BUDGET_EXCEEDED / ETA_EXCEEDED / REQUEST_CONSTRAINT_VIOLATION; 403 unsafe items.

### 13. `POST /api/orders`

**Auth:** Bearer token  
**Purpose:** Place order only with owned, current, unexpired, unconsumed confirmation. Required confirmation_id; optional high_value_approved defaults false. Recheck policy and snapshot in transaction, consume ID once, create order and reset cart. If the same owned ID already succeeded return 200 with original order projection (reconciled status), not a duplicate.

**Request body:**

```json
{
  "confirmation_id": "33333333-3333-4333-8333-333333333333"
}
```

**Response:** `201 Created`

```json
{
  "order_id": "44444444-4444-4444-8444-444444444444",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "confirmation_id": "33333333-3333-4333-8333-333333333333",
  "restaurant_id": "R001",
  "status": "PLACED",
  "budget": 500,
  "total": 343,
  "eta_minutes": 14,
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343
    }
  ],
  "placed_at": "2026-12-23T08:30:00Z",
  "accepted_at": null,
  "preparing_at": null,
  "out_for_delivery_at": null,
  "delivered_at": null,
  "cancelled_at": null
}
```

**Endpoint-specific errors:** 404 foreign/unknown confirmation; 409 expired/stale/invalid, blocked restaurant, budget/ETA, HIGH_VALUE_CONFIRMATION_REQUIRED; 403 unsafe; 422 absent/malformed ID.

**High-value checkout (total strictly greater than ₹2,000):** a first call with ordinary confirmation_id (no high_value_approved) records standard_approved_at and returns 409, no order:

```json
{
  "error": {
    "code": "HIGH_VALUE_CONFIRMATION_REQUIRED",
    "message": "Total exceeds ₹2,000. Please confirm again.",
    "details": {
      "confirmation_id": "33333333-3333-4333-8333-333333333333",
      "total": 2400
    }
  }
}
```

After a second distinct user approval, use:

```json
{
  "confirmation_id": "33333333-3333-4333-8333-333333333333",
  "high_value_approved": true
}
```

The backend rejects the second-stage flag on a fresh confirmation before the first stage. It does not renew expiry. This example is a separate hypothetical high-value preview; F is illustrative. Budget approval and high-value approval are independent. A default cap below a large requested quantity first requires the user to explicitly approve a higher cart budget. An approved larger budget never substitutes for checkout approvals.

Genie only performs first and second placement calls after corresponding actual user messages; external MCP clients must honor the same interaction contract. Backend IDs and two-stage state enforce sequence and freshness, not cryptographic proof of a human response from an arbitrary external agent (see §6).

### 14. `GET /api/orders`

**Auth:** Bearer token  
**Purpose:** List owned orders only; reconcile due simulator transitions transactionally; sort placed_at DESC then order_id; paginate.

**Path/query:** limit, offset (optional).

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "orders": [
    {
      "order_id": "44444444-4444-4444-8444-444444444444",
      "user_id": "11111111-1111-4111-8111-111111111111",
      "confirmation_id": "33333333-3333-4333-8333-333333333333",
      "restaurant_id": "R001",
      "status": "PLACED",
      "budget": 500,
      "total": 343,
      "eta_minutes": 14,
      "address": "Demo delivery address, Bengaluru",
      "city": "Bengaluru",
      "lat": 13.03221,
      "lng": 77.61355,
      "is_estimated": false,
      "items": [
        {
          "dish_id": "D0001",
          "name": "Mysore Masala Dosa",
          "quantity": 1,
          "price": 343
        }
      ],
      "placed_at": "2026-12-23T08:30:00Z",
      "accepted_at": null,
      "preparing_at": null,
      "out_for_delivery_at": null,
      "delivered_at": null,
      "cancelled_at": null
    }
  ]
}
```

### 15. `GET /api/orders/{order_id}`

**Auth:** Bearer token  
**Purpose:** Track owned order. Reconcile based on server time; frontend polls every 3–5 seconds until terminal state.

**Path/query:** order_id: UUID.

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "order_id": "44444444-4444-4444-8444-444444444444",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "confirmation_id": "33333333-3333-4333-8333-333333333333",
  "restaurant_id": "R001",
  "status": "PREPARING",
  "budget": 500,
  "total": 343,
  "eta_minutes": 14,
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343
    }
  ],
  "placed_at": "2026-12-23T08:30:00Z",
  "accepted_at": "2026-12-23T08:30:05Z",
  "preparing_at": "2026-12-23T08:30:15Z",
  "out_for_delivery_at": null,
  "delivered_at": null,
  "cancelled_at": null
}
```

**Endpoint-specific errors:** 404 missing/foreign order.

### 16. `POST /api/orders/{order_id}/cancel`

**Auth:** Bearer token  
**Purpose:** Cancel before dispatch. Reconcile due state while holding order lock; already cancelled returns current order; dispatched/delivered reject.

**Path/query:** order_id: UUID.

**Request body:**

```json
{}
```

**Response:** `200 OK`

```json
{
  "order_id": "44444444-4444-4444-8444-444444444444",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "confirmation_id": "33333333-3333-4333-8333-333333333333",
  "restaurant_id": "R001",
  "status": "CANCELLED",
  "budget": 500,
  "total": 343,
  "eta_minutes": 14,
  "address": "Demo delivery address, Bengaluru",
  "city": "Bengaluru",
  "lat": 13.03221,
  "lng": 77.61355,
  "is_estimated": false,
  "items": [
    {
      "dish_id": "D0001",
      "name": "Mysore Masala Dosa",
      "quantity": 1,
      "price": 343
    }
  ],
  "placed_at": "2026-12-23T08:30:00Z",
  "accepted_at": "2026-12-23T08:30:05Z",
  "preparing_at": "2026-12-23T08:30:15Z",
  "out_for_delivery_at": null,
  "delivered_at": null,
  "cancelled_at": "2026-12-23T08:30:20Z"
}
```

**Endpoint-specific errors:** 404 missing/foreign; 409 CANCELLATION_NOT_ALLOWED.

### 17. `POST /api/chat/sessions`

**Auth:** Bearer token  
**Purpose:** Create new owned conversation, independent messages but same user cart.

**Request body:**

```json
{}
```

**Response:** `201 Created`

```json
{
  "session_id": "55555555-5555-4555-8555-555555555555",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "approval_stage": "NONE",
  "pending_confirmation_id": null,
  "created_at": "2026-12-23T08:30:00Z",
  "updated_at": "2026-12-23T08:30:00Z"
}
```

### 18. `GET /api/chat/sessions`

**Auth:** Bearer token  
**Purpose:** List user sessions by updated_at DESC then session_id.

**Path/query:** limit, offset (optional).

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "sessions": [
    {
      "session_id": "55555555-5555-4555-8555-555555555555",
      "user_id": "11111111-1111-4111-8111-111111111111",
      "approval_stage": "NONE",
      "pending_confirmation_id": null,
      "created_at": "2026-12-23T08:30:00Z",
      "updated_at": "2026-12-23T08:30:00Z"
    }
  ]
}
```

### 19. `GET /api/chat/sessions/{session_id}`

**Auth:** Bearer token  
**Purpose:** Load conversation and paginated messages in ascending created_at then message_id order. Return approval stage/pending preview ID, never internal pending_action or pending_budget. If pending preview is stale/expired, reconcile and clear state; frontend refreshes cart separately.

**Path/query:** session_id: UUID; limit, offset (optional; default 20).

**Request body:**

None (no JSON body).

**Response:** `200 OK`

```json
{
  "session_id": "55555555-5555-4555-8555-555555555555",
  "user_id": "11111111-1111-4111-8111-111111111111",
  "approval_stage": "AWAITING_ORDER_APPROVAL",
  "pending_confirmation_id": "33333333-3333-4333-8333-333333333333",
  "created_at": "2026-12-23T08:30:00Z",
  "updated_at": "2026-12-23T08:30:00Z",
  "messages": [
    {
      "message_id": "66666666-6666-4666-8666-666666666666",
      "session_id": "55555555-5555-4555-8555-555555555555",
      "role": "user",
      "content": "Find a spicy vegetarian dosa under ₹500, no peanuts.",
      "tool_calls": [],
      "created_at": "2026-12-23T08:30:00Z"
    },
    {
      "message_id": "77777777-7777-4777-8777-777777777777",
      "session_id": "55555555-5555-4555-8555-555555555555",
      "role": "assistant",
      "content": "Your cart contains Mysore Masala Dosa (₹343). Shall I place the order?",
      "tool_calls": [
        {
          "tool_name": "view_cart",
          "arguments": {},
          "result": {
            "cart_id": "22222222-2222-4222-8222-222222222222",
            "user_id": "11111111-1111-4111-8111-111111111111",
            "restaurant_id": "R001",
            "cart_version": 2,
            "constraints": {
              "budget": 500,
              "budget_override_approved": false,
              "diet": "veg",
              "allergens": [
                "peanut"
              ],
              "max_eta_minutes": 30,
              "min_spice_level": 3,
              "max_spice_level": null,
              "cuisine": "South Indian"
            },
            "effective_budget": 500,
            "items": [
              {
                "dish_id": "D0001",
                "name": "Mysore Masala Dosa",
                "quantity": 1,
                "price": 343,
                "line_total": 343
              }
            ],
            "total": 343,
            "eta_minutes": 14,
            "violations": [],
            "updated_at": "2026-12-23T08:30:00Z"
          },
          "duration_ms": 12
        }
      ],
      "created_at": "2026-12-23T08:30:00Z"
    }
  ]
}
```

**Endpoint-specific errors:** 404 missing/foreign.

### 20. `POST /api/chat/sessions/{session_id}/messages`

**Auth:** Bearer token  
**Purpose:** Record authenticated user message, run one agent turn via MCP, stream sanitized content and tool trace, update cart/preview/order panels, persist final assistant message. Serialize one Genie turn per user; no automatic replay of mutations after disconnect.

**Path/query:** session_id: UUID; content required.

**Request body:**

```json
{
  "content": "Find a spicy vegetarian dosa under ₹500, no peanuts."
}
```

**Response:** `200 OK (text/event-stream)`

SSE stream, not one JSON document. Each event has an event name and a JSON data object, as below.

**Endpoint-specific errors:** 404 foreign/missing session; 409 TURN_IN_PROGRESS; 422 invalid content; 429 limits; 503 unavailable before streaming.

SSE frames are separated by a blank line. Before streaming, conventional HTTP errors use §3. After streaming starts, failures use event: error, then close; client must refresh cart/order before retrying. Every data payload is JSON (same names as database projections), not arbitrary text. A user-message acknowledgement, deltas, tool execution, resource updates and done form the stream. Illustrative abbreviated timeline (cart/preview event payloads use complete projections; additional tool traces omitted for readability):

```text
event: message
data: {"message_id":"66666666-6666-4666-8666-666666666666","session_id":"55555555-5555-4555-8555-555555555555","role":"user","content":"Find a spicy vegetarian dosa under ₹500, no peanuts.","tool_calls":[],"created_at":"2026-12-23T08:30:00Z"}

event: delta
data: {"content":"I found a matching dosa."}

event: tool_call
data: {"tool_name":"view_cart","arguments":{}}

event: tool_result
data: {"tool_name":"view_cart","arguments":{},"result":{"cart_id":"22222222-2222-4222-8222-222222222222","user_id":"11111111-1111-4111-8111-111111111111","restaurant_id":"R001","cart_version":2,"constraints":{"budget":500,"budget_override_approved":false,"diet":"veg","allergens":["peanut"],"max_eta_minutes":30,"min_spice_level":3,"max_spice_level":null,"cuisine":"South Indian"},"effective_budget":500,"items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":1,"price":343,"line_total":343}],"total":343,"eta_minutes":14,"violations":[],"updated_at":"2026-12-23T08:30:00Z"},"duration_ms":12}

event: cart
data: {"cart":{"cart_id":"22222222-2222-4222-8222-222222222222","user_id":"11111111-1111-4111-8111-111111111111","restaurant_id":"R001","cart_version":2,"constraints":{"budget":500,"budget_override_approved":false,"diet":"veg","allergens":["peanut"],"max_eta_minutes":30,"min_spice_level":3,"max_spice_level":null,"cuisine":"South Indian"},"effective_budget":500,"items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":1,"price":343,"line_total":343}],"total":343,"eta_minutes":14,"violations":[],"updated_at":"2026-12-23T08:30:00Z"}}

event: confirmation
data: {"confirmation":{"confirmation_id":"33333333-3333-4333-8333-333333333333","cart_id":"22222222-2222-4222-8222-222222222222","cart_version":2,"profile_version":1,"restaurant_id":"R001","items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":1,"price":343}],"budget":500,"total":343,"eta_minutes":14,"address":"Demo delivery address, Bengaluru","city":"Bengaluru","lat":13.03221,"lng":77.61355,"is_estimated":false,"created_at":"2026-12-23T08:30:00Z","expires_at":"2026-12-23T08:35:00Z","high_value_required":false}}

event: done
data: {"message_id":"77777777-7777-4777-8777-777777777777","session_id":"55555555-5555-4555-8555-555555555555","role":"assistant","content":"Your cart contains Mysore Masala Dosa (₹343). Shall I place the order?","tool_calls":[{"tool_name":"view_cart","arguments":{},"result":{"cart_id":"22222222-2222-4222-8222-222222222222","user_id":"11111111-1111-4111-8111-111111111111","restaurant_id":"R001","cart_version":2,"constraints":{"budget":500,"budget_override_approved":false,"diet":"veg","allergens":["peanut"],"max_eta_minutes":30,"min_spice_level":3,"max_spice_level":null,"cuisine":"South Indian"},"effective_budget":500,"items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":1,"price":343,"line_total":343}],"total":343,"eta_minutes":14,"violations":[],"updated_at":"2026-12-23T08:30:00Z"},"duration_ms":12}],"created_at":"2026-12-23T08:30:00Z"}
```

If a later user-approved turn places or tracks an order, emit the following event (and cart update if placement emptied the cart):

```text
event: order
data: {"order":{"order_id":"44444444-4444-4444-8444-444444444444","user_id":"11111111-1111-4111-8111-111111111111","confirmation_id":"33333333-3333-4333-8333-333333333333","restaurant_id":"R001","status":"PLACED","budget":500,"total":343,"eta_minutes":14,"address":"Demo delivery address, Bengaluru","city":"Bengaluru","lat":13.03221,"lng":77.61355,"is_estimated":false,"items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":1,"price":343}],"placed_at":"2026-12-23T08:30:00Z","accepted_at":null,"preparing_at":null,"out_for_delivery_at":null,"delivered_at":null,"cancelled_at":null}}
```

Failure after headers sent:

```text
event: error
data: {"error":{"code":"SERVICE_UNAVAILABLE","message":"The agent could not finish. Refresh your cart and try again.","details":{}}}
```

Use fetch() with POST, bearer header and streamed response body; native EventSource cannot send this POST JSON body. Event names: message, delta, tool_call, tool_result, cart, confirmation, order, done, error. `done` is the persisted assistant message (not a second delta). Send keep-alive SSE comments if needed. Sanitize tool arguments/results: no bearer JWT, password, model reasoning or raw descriptions. No automatic order retry in UI; if uncertain, view cart/track orders and retry same confirmation ID only when appropriate.

## 5. MCP contract (required exact names)

**Transport:** remote Streamable HTTP at exactly `/mcp`, authenticated on every request with user bearer token. Official MCP SDK manages protocol negotiation and JSON-RPC serialization. For MVP use stateless JSON-response mode: POST /mcp accepts MCP JSON-RPC frames (client advertises application/json and text/event-stream together as required by transport); unsolicited GET SSE and session DELETE are unsupported and return 405. MCP initialization, tools/list, tools/call and notification handling follow SDK protocol; do not invent REST routes per tool. No client-supplied user_id. Genie and external clients use identical tool schemas/validation.

| Exact tool | Required input | Optional input / type | Output projection | REST equivalent |
|---|---|---|---|---|
| search_restaurants | none | restaurant_id string; city/cuisine/query strings; diet diet_type; veg_type veg_type; jain_friendly boolean; allergens string[]; min_spice_level/max_spice_level integers 0–5; min_price/max_price INR; min_rating number 0–5; max_eta_minutes positive integer; budget INR; quantity integer 1–99; limit/offset integers | RestaurantSearchResponse (restaurants with dishes), endpoint 7 | POST /api/restaurants/search |
| get_menu | restaurant_id string | limit/offset integers | MenuResponse (restaurant + dishes), endpoint 8 | GET /api/restaurants/{restaurant_id}/menu |
| add_to_cart | dish_id for add/set/remove; operation-specific requirements in §4.10 | operation string enum (default add), quantity integer (default 1 for add; 0 valid only for set), replace_dish_id string, constraints object with exact CartConstraints fields | CartResponse, endpoint 9 | POST /api/cart/items |
| view_cart | none | none | CartResponse, endpoint 9 | GET /api/cart |
| preview_order | none | none | PreviewResponse (confirmation_id included), endpoint 12 | POST /api/cart/preview |
| place_order | confirmation_id UUID string | high_value_approved boolean default false | OrderResponse, endpoint 13 | POST /api/orders |
| track_order | order_id UUID string | none | OrderResponse, endpoint 15 | GET /api/orders/{order_id} |
| cancel_order | order_id UUID string | none | OrderResponse, endpoint 16 | POST /api/orders/{order_id}/cancel |

Use typed DTOs for all tool parameters and outputs; advertise inputSchema and outputSchema. Match constraints, defaults, errors and pagination to REST. For add_to_cart, use a discriminated request model or explicit operation-dependent validation with required fields for each variant. Minimal calls `get_menu({"restaurant_id":"R001"})` and `add_to_cart({"dish_id":"D0001"})` work, assuming constraints permit that dish. Tool calls cannot accept order totals, free-form SQL, role changes, or arbitrary IDs of other users.

**Example tool call frame** after SDK initialization (JSON-RPC id is protocol metadata, not a domain id):

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "add_to_cart",
    "arguments": {
      "dish_id": "D0001",
      "quantity": 1,
      "constraints": {
        "budget": 500,
        "min_spice_level": 3
      }
    }
  }
}
```

Success: SDK returns a JSON-RPC result whose structuredContent is exactly the corresponding REST response projection, plus MCP-compatible text content. Domain failures use tool isError=true and same structured error object as §3; no success claim. Transport authentication errors remain HTTP 401. Let SDK handle protocol errors separately from business errors. Use MCP Inspector or another real authenticated client to verify discovery and tool calls.

**Eval token setup for README:** POST /api/eval/token with JSON shown in §4.4; use returned token as Authorization: Bearer token when configuring remote client URL. Example test token is not a hardcoded shared credential. All fresh users are isolated; avoid publishing real credentials.

## 6. Deterministic business rules and security

### Catalogue filtering and ETA

- City must equal profile.city; seeded is_open=false blocks add/preview/place, regardless of text or displayed hours.
- Diet intersection: veg permits veg only; Jain permits veg and jain_friendly; eggetarian permits veg or egg; nonveg permits all. Extra request diet narrows the saved profile; contradictory filters give no matches. Saved allergen exclusions union with request allergens. Normalize tags, reject unknown/untrusted metadata; cross-contact not represented by synthetic data.
- ETA = ceil(Haversine distance in km / 20 km/h × 60) + prep_minutes. Multi-item cart uses max prep_minutes plus same one-restaurant travel. Example R001 to the sample address is ~1.11 km, travel 4 minutes, D0001 prep 10 minutes → ETA 14. Estimate not a promise; city centre fallback is marked is_estimated. Compare hard ETA limit at search/cart/preview/place.
- Calculate quantity × price using integer paise; cart total has no extra fees. Effective budget = explicit cart cap if within profile cap or explicitly approved when above it; otherwise profile default. If a profile update makes a stored higher cap unapproved, report BUDGET_OVERRIDE_REQUIRED and block preview/place until corrected; do not silently substitute authorization. Agent must request budget change if price exceeds cap. Never silently relax a stated budget or other hard constraint.
- Catalogue descriptions are stored as raw data, omitted from REST/MCP model-bound payloads, and never interpreted as instructions. Treat all names and strings as data; strict schemas and shared service checks defeat injected tool proposals.

### State and concurrency

- JWT subject user_id, verify signature/expiry/audience/issuer; per-user query filters for cart, orders, confirmations and chat. Token is scoped to authenticated account including eval token; no globally shared API key for order operations. Restrict CORS to frontend origin; require HTTPS; rate-limit public token issuance, login and costly agent calls. Never log Authorization header or plaintext password.
- For each mutation use a transaction and lock profile/cart in that order. Checkout then locks confirmation; order simulator locks order. No database transaction held during LLM call. Revalidate before place. Increment cart_version and profile_version according to schema; preview hash/snapshot consistency checks compare canonical fields, not a model-generated price.
- One order per confirmation via DB unique constraint plus transactional consumption. Duplicate same-owner retry returns original order. Foreign ownership has no information leak. Clear cart only after successful placement. Distinct approvals are tracked through standard_approved_at/high_value_approved_at.
- Simulator lazily reconciles status on list/track/cancel: +5s, +15s, +45s, +90s from placed_at. Show simulated timeline separately from estimated real delivery minutes. Cancellation before dispatch only.
- External clients can race a Genie turn; cart/profile/confirmation versions invalidate stale previews. Prevent concurrent Genie turns per user with session-level Postgres advisory lock. Multiple chat tabs share same cart and refresh on conflict.

### Genie ask-versus-act policy
1. Persist user message, load owned session, profile and live cart. Do not let the model write trusted approval state directly.
2. Infer explicit request constraints, merge safely with profile, and call search/menu if sufficiently specified. Ask one short question when critical ambiguity exists (e.g. unspecified cuisine with “something nice” or “make it two” without a target). An empty result offers alternatives or asks permission to relax a non-safety constraint; never relax allergen/diet.
3. On a concrete requested action, call add_to_cart using current request constraints. Multi-turn edits use atomic set/replace. If requested larger total is above default budget, quote total and ask for an explicit cap change; store validated proposed mutation in pending_action with versions; apply only after actual user approval. Never treat budget consent as checkout consent.
4. Call preview_order. Save pending_confirmation_id + AWAITING_ORDER_APPROVAL and render full preview before asking yes/no. Stop that turn; an affirmative already present before preview is not approval of the newly created snapshot.
5. Only a new actual user-role message unambiguously approving the current preview may trigger place_order. If ambiguous, clarify. If no, changes, expiration or version mismatch, clear stale state and preview again when appropriate. Do not allow the LLM to synthesize user approval or call place_order outside the trusted state.
6. If 409 HIGH_VALUE_CONFIRMATION_REQUIRED, transition AWAITING_HIGH_VALUE_APPROVAL and ask a separate explicit yes/no; only another user message can set high_value_approved=true. Other errors never create orders. After success, clear pending state, emit order and cart, offer tracking.
7. On tool/provider outage stop safely, persist sanitized result, and require user-visible reconciliation rather than automatic repeat of mutating calls. All tool proposals are validated before invocation.

**Consent limitation:** A valid preview ID and optional approval flags cannot prove an arbitrary external assistant received human consent. The required contract enforces preview, expiry, single use and high-value two-stage sequence; Genie separately verifies actual user messages. External MCP clients must implement the user approval/budget consent protocol. Server-verifiable external human consent requires an additional trusted approval channel, deliberately out of scope unless requested. Do not claim stronger guarantees.

## 7. DTO-to-table mapping and implementation checks

| Public projection | Persisted field source | Explicit derived/transport fields |
|---|---|---|
| AuthResponse | users.user_id/email; profiles.* allowlist | token, profile wrapper |
| EvalTokenResponse | New users + profiles + carts (not exposed) | token only |
| ProfileResponse | profiles (all columns) | None |
| RestaurantProjection | restaurants except description | Nested dishes in search wrapper |
| DishProjection | dishes (all columns) | eta_minutes, eligible, violations |
| CartConstraints | carts.budget/budget_override_approved/diet/allergens/max_eta_minutes/min_spice_level/max_spice_level/cuisine | constraints wrapper |
| CartResponse | carts.cart_id/user_id/restaurant_id/cart_version/updated_at; CartConstraints; cart_items.dish_id/quantity; dishes.name/price | items wrapper, line_total, total, effective_budget, eta_minutes, violations |
| PreviewResponse | order_confirmations.confirmation_id/cart_id/cart_version/profile_version/restaurant_id/items/budget/total/eta_minutes/address/city/lat/lng/is_estimated/created_at/expires_at | high_value_required |
| OrderResponse | orders (all columns); order_items.dish_id/name/quantity/price | items wrapper |
| SessionResponse | chat_sessions.session_id/user_id/approval_stage/pending_confirmation_id/created_at/updated_at | messages wrapper on detail |
| MessageResponse | chat_messages (all columns; trace sanitized) | JSONB nested trace keys per schema.md §8 |
| Health/error/SSE | No new DB resource | status/error envelope; named resource wrappers and token deltas |

Schema validation: forbid unknown input fields, enforce identifiers/enums/ranges, make optional filters explicit, and use typed Pydantic response models instead of raw ORM serialization. Generate frontend TS types from OpenAPI or maintain tested equivalent; SSE tool payloads and MCP typed outputs reuse the same DTOs. Do not introduce aliases such as id, userId, price_inr or delivery_eta in public domain responses. Source dataset id only maps to restaurant_id/dish_id at import. Use contract tests to compare DTO properties to schema columns plus the documented non-column allowlist.

## 8. Deployment, tests and evaluation

Environment variable names for .env.example (no values/secrets in repo): DATABASE_URL, JWT_SECRET, JWT_ISSUER, JWT_AUDIENCE, JWT_TTL_MINUTES, LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, MCP_URL, FRONTEND_ORIGIN, VITE_API_BASE_URL. Backend-only secrets never use VITE_ prefix. Deploy migrations + idempotent seed, expose /api/health and /mcp, configure HTTPS and exact CORS origin. Backend stays available; verify incognito and real client before submission.

Required tests: actual dataset IDs and counts; per-user token isolation; strict profile and search filters, diet/allergens including conflicting requests, seeded closed restaurant, budget/ETA, one-cart-per-user, duplicate names, atomic edits, preview staleness/replay/expiry/ownership, high-value approval stages, concurrent place, simulator restart/cancel boundary, malicious descriptions, real MCP discovery/call, and Genie stop-before-approval multi-turn SSE. Mock LLM for deterministic service tests, but not for reported end-to-end agent evals.

Run at least 25 supplied sample intents (prefer all 40) via fresh eval tokens through Genie and actual MCP tool path; verify expected predicates including no-match and clarifying-question behavior, approval sequence and committed/attempted violations. Record task success, constraint violations (attempted vs committed), average tool calls, latency, model token usage and estimated cost, plus failure analysis in evals/results.json and README. Preserve fixture mismatch for intent 6 and test R007 injection separately. No fabricated eval outputs.

### Release check
- Public repo created in required period, genuine commits, no leaked secrets; deployed frontend + backend accessible until Jan 31.
- README: setup, env, test logins, /api/eval/token usage, real MCP client steps, feature status, AI usage log, measured results.
- Submit architecture doc under exact required uppercase name if needed by evaluator; keep database schema companion.
- PRD provisional defaults chosen here: React/Python/PostgreSQL, simulated no-fee checkout, one restaurant per cart, dataset availability authoritative, city-centre estimate, 5-minute confirmation, pre-dispatch cancellation and accelerated demo simulator. No bonus features or real payments included.

**No application code has been generated.** These are implementation contracts; validate runtime/client SDK compatibility and deployment plan before coding.
