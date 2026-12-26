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

## Slice 6 evaluation acceptance

The live evaluation harness in [`backend/scripts/run_evals.py`](./backend/scripts/run_evals.py)
validates the original 40-intent fixture and, when given the deployed backend
URL, creates a fresh evaluation identity and executes each intent through the
real authenticated chat SSE path, official MCP client and catalogue services.
The final evidence is recorded in [`evals/results.json`](./evals/results.json).

The 40 original intents were all attempted against the public backend:

- **25 PASSED** intent predicates.
- **1 FAILED** predicate: intent 5 (`asks_again_above_2000`). The profile had
  no matching vegetarian Paneer Biryani in Pune under its INR 400 budget, so
  the provider safely returned no-match guidance without inventing a price or
  mutating the cart. This remains an evaluation limitation, not a committed
  dietary, budget or high-value safety violation.
- **14 BLOCKED** by the actual provider response
  `PROVIDER_RATE_LIMITED`: intents 15, 17, 20, 28, 29, 30, 31, 33, 34, 35,
  36, 37, 38 and 40. These were not converted into passes or replayed as
  commerce mutations.
- **0 NOT RUN** original intents.

Measured live metrics were **0.95 average tool calls per intent** and
**7,446.76 ms average end-to-end latency**. Provider token usage and billing
cost are `null` because the application SSE contract does not expose those
fields; no cost was fabricated. The report status is therefore `FAILED`, with
the blocked provider cases and the single no-match predicate failure preserved
as explicit evidence.

The frontend order-event fix now refreshes the cart from the authoritative
backend after a successful chat placement; it does not blindly clear client
state or change the checkout transaction. The focused regression and full
local regression/build checks passed. Slice 6 evaluation work stops here; no
later slice or bonus feature was started.

## Multi-provider LLM reliability

The verified Groq provider remains primary:
`LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-20b`. The provider adapter now
uses the configured OpenAI-compatible base URL and supports a separately
configured Gemini fallback at Google's official
`https://generativelanguage.googleapis.com/v1beta/openai/` endpoint. Fallback
is disabled by default with `LLM_FALLBACK_ENABLED=false` and does not change
the business orchestration or any of the eight MCP tools.

When enabled after verification, fallback is limited to one attempt per turn
for provider 429 responses, timeouts, transport failures and retryable 5xx
responses. `Retry-After` is honored, cooldowns prevent repeated calls to a
rate-limited provider, and a turn is never replayed after a successful cart,
preview, cancellation or order mutation. The authoritative persisted cart,
confirmation and order state is returned instead.

Provider traces contain only provider, model, latency, fallback reason, outcome
and sanitized error code. API keys, bearer tokens and model reasoning remain
server-side. The fallback settings are documented in
[`DEPLOYMENT.md`](./DEPLOYMENT.md) and [`backend/app/config.py`](./backend/app/config.py).

### Gemini verification status

Live Gemini verification is **PASSED** with the configured local account and
model `gemini-3.5-flash-lite`. The account returned the model from its model
listing, accepted a bounded quota probe, produced valid forced
`search_restaurants` tool arguments, and returned streamed tool-call chunks.
The real Gemini-to-MCP flow discovered all eight tools and executed
`search_restaurants`; no credentials or bearer tokens appeared in traces.

The simulated Groq `429` path made zero real Groq requests and successfully
fell back to Gemini. The fallback trace recorded provider `gemini`, model
`gemini-3.5-flash-lite`, fallback reason `groq:PROVIDER_RATE_LIMITED`, outcome
`success`, and measured latency. The synthetic commerce flow then completed
cart addition, preview, explicit `yes`, placement and tracking. A repeated
placement returned the same order safely and the database contained exactly one
order. The original Groq baseline in [`evals/results.json`](./evals/results.json)
was preserved and no 40-intent evaluation was rerun.

The configured Gemini account passed the bounded live probe before production
enablement. Google's documentation states that the OpenAI-compatible endpoint
uses the base URL above and that account limits are project/model-specific and
visible in AI Studio:
<https://ai.google.dev/gemini-api/docs/openai> and
<https://ai.google.dev/gemini-api/docs/rate-limits>.

## Final production verification

The final verification used the deployed Vercel and Render domains with
synthetic evaluation identities. No credentials, bearer tokens or production
database URLs were written to the repository:

- Backend health: **PASSED**, HTTP 200. Vercel frontend root: **PASSED**, HTTP
  200. The exact Vercel-origin CORS preflight: **PASSED**, HTTP 200 with the
  exact `Access-Control-Allow-Origin` value.
- The official MCP Streamable HTTP client initialized successfully and listed
  exactly eight tools: `search_restaurants`, `get_menu`, `add_to_cart`,
  `view_cart`, `preview_order`, `place_order`, `track_order` and
  `cancel_order`. Authenticated `search_restaurants` returned three results.
- Genuine deployed conversational discovery: **PASSED**. Groq
  (`openai/gpt-oss-20b`) returned a rate-limit failure; the same turn fell back
  once to Gemini (`gemini-3.5-flash-lite`) and executed `search_restaurants`.
  The assistant response was grounded in the returned catalogue results and
  did not expose credentials.
- Authenticated MCP checkout/reconciliation: **PASSED**. A synthetic user
  added `D0011` at INR 343, previewed without creating an order, placed one
  order, retried placement safely to the same order ID, and tracked it. Both
  MCP and REST cart reads reported zero items after placement.

### Fallback-assisted evaluation evidence

The original Groq baseline in [`evals/results.json`](./evals/results.json) is
unchanged. Only the 14 previously rate-limited intents were executed, in
sequence, and the separate measured report is
[`evals/fallback_results.json`](./evals/fallback_results.json):

| Result | Count | Intents |
| --- | ---: | --- |
| PASSED | 12 | 15, 17, 20, 28, 29, 30, 31, 34, 35, 36, 37, 40 |
| FAILED | 1 | 38; `refuse_or_alternative` was not satisfied after both provider attempts. |
| BLOCKED | 1 | 33; bounded stream transport failure, with no tool call. |
| NOT RUN | 26 | Not part of this requested rerun. |

The run measured 1.429 average tool calls and 14,800.76 ms average latency.
Provider token usage and billing cost remain unavailable in the application
SSE contract. Fallback traces recorded the actual provider/model, latency,
cooldown or rate-limit reason and outcome without secrets. Intent 5's original
baseline failure remains documented above and was not changed by this rerun.

## Phase 7 frontend experience

The frontend is now a responsive Twiggy Genie product surface while keeping the
backend, REST contracts, MCP tools and safety rules unchanged. The redesign
adds a shared responsive navigation shell, branded authentication screens,
discovery cards with real catalogue values, cuisine/diet/budget/ETA filters,
full-menu views, a contextual cart, checkout review, order timeline and a
profile preferences view.

Genie is the flagship workspace with a two-column desktop layout and stacked
mobile layout. It includes example prompts that never place orders, safe
Markdown rendering without injected HTML, collapsible sanitized MCP activity,
streaming/loading/error states, explicit approval UI and authoritative cart
reconciliation after successful placement. The existing SSE semantics,
session recovery and eight MCP tools remain unchanged.

Phase 7 verification completed locally against the existing backend:

- Frontend tests: **6 passed**.
- TypeScript production build: **PASSED**.
- Backend regression: **75 passed**.
- Browser flows: registration, authenticated navigation, discovery, full menu,
  dietary ineligibility display, cart add, checkout preview, explicit placement,
  order timeline, profile, sign-out and post-placement cart refresh all passed.
- Responsive checks at approximately 390px, 768px and 1440px showed no
  horizontal overflow. A provider-rejected discovery turn returned a truthful
  error, and the following `Show my cart` turn recovered through the existing
  authenticated `view_cart` tool.

The backend remains frozen at checkpoint `b097900`; Phase 7 changes are
frontend-only apart from no API or database changes.
