# Twiggy Genie

The current repository contains the verified FastAPI/React/PostgreSQL runtime,
incremental Alembic migrations, authenticated discovery, transactional cart
management, checkout previews, confirmation-safe order placement, simulated
order tracking and Streamable HTTP MCP transport at `/mcp`. Deployment
preparation for the early deployment is documented separately.

## Local setup

Copy `.env.example` to `.env` only for local use, then start the existing
PostgreSQL service without changing its configuration:

```powershell
docker compose up -d postgres
Set-Location .\backend
uv sync --locked
uv run --locked alembic -c alembic.ini upgrade head
```

## Corrected Windows backend startup

Run the backend from the `backend` directory through `run_server.py`. This
selects the Windows Selector event loop required by psycopg's async driver:

```powershell
Set-Location .\backend
uv run --locked python .\run_server.py
```

The health endpoint is `http://127.0.0.1:8000/api/health` and the MCP endpoint
is exactly `http://127.0.0.1:8000/mcp`. MCP and discovery require a valid bearer
token in the current implementation.

## Deployment

The Stage 2C deployment procedure and its current verification status are in
[`DEPLOYMENT.md`](./DEPLOYMENT.md). It prepares Render, Neon and Vercel without
committing runtime credentials.

## Verification

```powershell
uv run --locked pytest -q                         # from backend/
uv run --locked ruff check app tests scripts      # from backend/
Set-Location ..\frontend
npm ci
npm test -- --run
npm run build
Set-Location ..
uv run --project backend python backend\scripts\run_evals.py
```

The evaluation command validates the unchanged 40-intent fixture against the
current deterministic application observations.

## Stage 2C production verification

Verified on the deployed domains:

- `https://twiggy-zeta.vercel.app` → `https://twiggy-uop5.onrender.com`.
- Exact CORS preflight: **PASSED**, HTTP 200 with
  `Access-Control-Allow-Origin: https://twiggy-zeta.vercel.app`.
- Synthetic registration, login and profile persistence: **PASSED**. City,
  deterministic coordinates, budget and allergen updates persisted.
- Official MCP Streamable HTTP client: **PASSED**. Exactly
  `search_restaurants` and `get_menu` were discovered and invoked.
- REST/MCP parity: **PASSED** for restaurant IDs, dish IDs and menu IDs.
- Invalid bearer token: **PASSED**, rejected with HTTP 401.
- Untrusted MCP host and origin: **PASSED**, both rejected with HTTP 403.
- Real Groq-to-MCP discovery: **PASSED** with provider `groq`, model
  `openai/gpt-oss-20b`; the response was grounded in tool results and honored
  vegetarian, peanut-free, ₹500 budget and 30-minute ETA constraints.
- The Agents SDK emitted non-fatal redacted tracing 401 notices; they did not
  affect the provider response or MCP tool execution.

### Dabeli investigation

Using one production profile, broad vegetarian discovery and explicit
`query: "Dabeli"` search with an ₹800 budget both returned the same 12 Dabeli
dishes, including ₹92 dishes. After the profile stored a peanut exclusion,
the same explicit query returned no Dabeli dishes because every Dabeli record
contains the `peanut` allergen. This is expected policy filtering, not a search
defect. Stored vegetarian and allergen restrictions remained effective when
request filters attempted to broaden them.

Production `/docs` returned 404 (Swagger is disabled) and ordinary `GET /mcp`
returned 405 (MCP is authenticated POST-only); neither is a deployment failure.

## Slice 3 local acceptance

Slice 3 was verified against the existing PostgreSQL database without resetting
data. Alembic advanced from `0002_identity_profiles_carts` to
`0003_cart_items`; `alembic check` reported no schema drift. The full backend
suite passed (`43 passed`), the focused changed-file Ruff check passed, and the
frontend suite/build passed (`1 passed`; production build succeeded).

The official MCP SDK completed an authenticated discovery-to-cart flow against
the local Uvicorn application. `tools/list` returned exactly
`search_restaurants`, `get_menu`, `add_to_cart` and `view_cart`; constrained
search returned `R001` and `R085` with REST parity; `add_to_cart` and
`view_cart` returned the same server-calculated cart as REST (`D0001`, ₹343);
no restaurant descriptions were exposed; and an invalid bearer token returned
401. Temporary evaluation users and runtime logs from that smoke test were
removed; ignored caches and build output are not tracked.

## Slice 4 local acceptance

Slice 4 was verified against the existing PostgreSQL database without resetting
data. Alembic advanced from `0003_cart_items` to
`0004_confirmations_orders`; `alembic check` reported no schema drift. The full
backend suite passed (`52 passed`), Ruff passed for `app`, `tests` and
`scripts`, and the frontend suite/build passed (`1 passed`; production build
succeeded).

The official MCP SDK (`mcp==1.30.0`) listed exactly eight tools and completed
the authenticated flow `search_restaurants` → `get_menu` → `add_to_cart` →
`view_cart` → `preview_order` → `place_order` → `track_order`, plus a separate
cancellation flow. Authoritative price/item snapshots were persisted and the
cart was cleared atomically. Temporary diagnostic evaluation users and the
local server log were removed; no production deployment was changed for Slice
4.

## Slice 5 local acceptance

Slice 5 adds authenticated, per-user Genie conversations with persisted
messages, sanitized SSE tool traces, deterministic approval state and a
transaction-safe, expiring conversation-turn lease. Alembic is at
`0006_chat_turn_leases`; `alembic check` reports no schema drift. The full
backend suite passes (`62 passed`), scoped Ruff passes for `app`, `tests` and
`scripts`, and the frontend suite/build passes (`3 passed`; production build
succeeds).

The reliability remediation classifies provider rate limits, timeouts,
transport failures and MCP failures without exposing exception details. A
partial successful cart or preview result is persisted and streamed back to
the client, and failed/interrupted turns trigger an authoritative cart refresh.
The lease uses short transactions, a heartbeat and expiry recovery, so it does
not hold session-level PostgreSQL state across a model request or depend on a
non-pooled connection.

The live local smoke used OpenAI Agents SDK `0.29.0`, official MCP SDK
`1.30.0`, and the configured Groq-compatible provider/model
`openai/gpt-oss-20b`. It discovered all eight MCP tools, executed authenticated
search/menu/cart/preview calls, streamed a real discovery turn, then completed
preview → explicit user `yes` → `place_order` → `track_order`. The targeted
intent-routing regression additionally verified stable candidate IDs, exact
price-variant selection, deterministic `view_cart`/`preview_order`/`track_order`
routing, selection-state clearing and no-preview approval rejection. The live
placement used the selected INR 343 dish (`D0018`) exactly once, then the
synthetic user and order were removed. Tool traces exposed names, safe
arguments, results and latency only; bearer tokens, credentials, descriptions
and hidden reasoning were not persisted or streamed.
