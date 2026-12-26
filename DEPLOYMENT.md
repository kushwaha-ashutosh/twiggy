# Stage 2C deployment

## Status

The current Render/Vercel deployment is publicly reachable and Stage 2C
integration verification passed for the configured domains below. Runtime
credentials remain managed by the hosting dashboards and are not stored here.

## Production layout

- **Backend:** Render web service using the repository-root Docker context and
  [`backend/Dockerfile`](./backend/Dockerfile).
- **Database:** Neon PostgreSQL, supplied at runtime through `DATABASE_URL`.
- **Frontend:** Vercel project rooted at [`frontend/`](./frontend/), with
  [`frontend/vercel.json`](./frontend/vercel.json).
- **MCP:** the backend exposes the authenticated Streamable HTTP endpoint at
  `/mcp`; `MCP_URL` is the public HTTPS URL used by the internal client.

## Render dashboard settings

Create a **Web Service** from the repository and choose the **Free** instance
type initially. If using the Blueprint, select [`render.yaml`](./render.yaml),
which already sets these values:

| Setting | Value |
| --- | --- |
| Runtime | Docker |
| Dockerfile path | `./backend/Dockerfile` |
| Docker build context | repository root (`.`) |
| Plan | Free |
| Health check path | `/api/health` |
| Start command | Dockerfile `CMD` |

The Docker startup wrapper runs, in order:

```text
python -m alembic -c alembic.ini upgrade head
python -m scripts.seed
python run_server.py
```

The Docker image starts the wrapper with its prebuilt production interpreter
(`.venv/bin/python`) so Render does not resynchronize development dependencies
at runtime.

Alembic is incremental and the seed operation upserts by the original IDs, so
Render retries do not create duplicate catalogue rows. The server inherits
Render's `PORT` and binds to `0.0.0.0`. Do not add a second web process.

Set the following environment variables in Render's Environment page. Values
marked secret must be entered as secrets and must never be committed:

| Variable | Value or source | Secret |
| --- | --- | --- |
| `APP_ENV` | `production` | No |
| `HOST` | `0.0.0.0` | No |
| `DATABASE_URL` | Neon SQLAlchemy URL using `postgresql+psycopg://` and TLS | Yes |
| `JWT_SECRET` | newly generated random value, at least 32 characters | Yes |
| `JWT_ISSUER` | `twiggy-genie` | No |
| `JWT_AUDIENCE` | `twiggy-genie-client` | No |
| `JWT_TTL_MINUTES` | `30` | No |
| `FRONTEND_ORIGIN` | exact Vercel HTTPS origin, no trailing path | No |
| `MCP_URL` | exact Render HTTPS URL ending in `/mcp` | No |
| `MCP_PATH` | `/mcp` | No |
| `LLM_PROVIDER` | `groq` | No |
| `LLM_MODEL` | `openai/gpt-oss-20b` | No |
| `LLM_API_KEY` | provider key | Yes |

For the current deployed domains, the dashboard values must be exactly:

```text
FRONTEND_ORIGIN=https://twiggy-zeta.vercel.app
MCP_URL=https://twiggy-uop5.onrender.com/mcp
```

Do not add a trailing slash to `FRONTEND_ORIGIN`. The MCP server derives its
restricted allowed host from `MCP_URL` and its restricted allowed origin from
`FRONTEND_ORIGIN`.

The production settings validator fails startup for a local database URL, a
short JWT secret, non-HTTPS frontend/MCP URLs, or missing LLM settings. The
Docker build excludes `.env` files, logs and Python cache files; credentials
are runtime-only environment values.

## Neon database setup

Create a Neon project and database without changing the local database. Copy
the pooled or direct connection string into Render as `DATABASE_URL`, changing
the SQLAlchemy scheme to `postgresql+psycopg://` if the copied URL uses the
plain `postgresql://` scheme. Preserve TLS parameters such as
`sslmode=require`. Do not place the production URL in this repository.

Render's startup wrapper applies the existing migrations through the current
head (`0005_chat`) and then runs the canonical, idempotent
seed from [`backend/scripts/seed.py`](./backend/scripts/seed.py). It does not
reset or drop tables.

## Vercel dashboard settings

Create a Vercel project from the same repository with:

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Install command | `npm ci` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Framework preset | Vite |

Set only this frontend environment variable:

```text
VITE_API_BASE_URL=https://<render-service>.onrender.com
```

`VITE_API_BASE_URL` is intentionally the only backend URL exposed to the
browser. Never use a `VITE_` variable for a secret. After the Vercel domain is
known, set the exact origin (for example `https://<project>.vercel.app`) as
Render's `FRONTEND_ORIGIN`, then redeploy the backend if that value changed.

## Verification after credentials and URLs are supplied

Use bounded requests against the real HTTPS URLs:

```powershell
curl.exe --fail-with-body --max-time 15 https://<render-service>.onrender.com/api/health

curl.exe --fail-with-body --max-time 15 -X POST `
  https://<render-service>.onrender.com/api/eval/token `
  -H "Content-Type: application/json" `
  -d '{"city":"Bengaluru"}'

curl.exe --fail-with-body --max-time 15 -X POST `
  https://<render-service>.onrender.com/api/restaurants/search `
  -H "Authorization: Bearer <evaluation-token>" `
  -H "Content-Type: application/json" `
  -d '{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500,"max_eta_minutes":30}'
```

The final production check must use the official MCP client with the same
evaluation token against `https://<render-service>.onrender.com/mcp`, verify
initialization and exactly `search_restaurants` / `get_menu`, invoke one tool,
and compare its result with the REST result. Do not paste tokens or response
headers into logs or commit them.

## Actual Stage 2C production verification

- CORS preflight from `https://twiggy-zeta.vercel.app`: **PASSED**, HTTP 200
  with the exact `Access-Control-Allow-Origin` value.
- Synthetic registration, login and profile persistence: **PASSED**.
- Official MCP client initialization and tool discovery: **PASSED**;
  exactly `search_restaurants` and `get_menu` were exposed.
- Authenticated MCP `search_restaurants` and `get_menu`: **PASSED**.
- REST/MCP restaurant IDs, dish IDs and menu IDs: **PASSED**, identical.
- Invalid token: **PASSED**, HTTP 401. Untrusted host and origin: **PASSED**,
  HTTP 403.
- Real Groq-to-MCP flow: **PASSED** using `openai/gpt-oss-20b`; the final
  answer was grounded in catalogue tool results and respected vegetarian,
  peanut-free, budget and ETA constraints.
- The Agents SDK emitted non-fatal redacted tracing 401 notices; provider and
  MCP execution still completed successfully.

### Dabeli result

With the same vegetarian profile and an ₹800 request budget, broad discovery
and explicit Dabeli search both returned 12 matching dishes, including ₹92
dishes. Once `peanut` was stored as a profile exclusion, the same Dabeli
search returned zero results because Dabeli rows contain `peanut`. The
inconsistency was expected allergen policy behavior, not a query defect.

Production `/docs` returned 404 because documentation is disabled, and
ordinary `GET /mcp` returned 405 because the MCP endpoint is authenticated
POST-only. These are expected responses.

## Slice 3 local verification note

The deployment documented above remains the verified Stage 2C deployment; no
production database was reset or redeployed for Slice 3. Local acceptance was
run against the existing PostgreSQL database after the incremental
`0003_cart_items` migration. The full backend suite passed (`43 passed`),
`alembic check` reported no drift, and the frontend tests/build passed.

The official MCP SDK authenticated with a fresh evaluation token and completed
search → `add_to_cart` → `view_cart`. Exactly four tools were listed, REST/MCP
cart and search projections were equal, the cart contained `D0001` at the
server-calculated total of ₹343, and invalid MCP bearer authentication returned
401. This is a local Slice 3 result; public production cart verification is
intentionally not claimed here.

## Slice 4 local verification note

Slice 4 was completed locally against the existing PostgreSQL database; the
public Stage 2C deployment was not reset or redeployed. The incremental
`0005_chat` migration is the current head, and `alembic check`
reported no schema drift. The full backend regression suite passed (`52
passed`), Ruff passed for `app`, `tests` and `scripts`, and the frontend suite
and production build passed (`1 passed`; build succeeded).

The installed official MCP SDK (`mcp==1.30.0`) connected to the local
Streamable HTTP endpoint with a fresh evaluation token. It discovered exactly
the eight required tools, completed authenticated discovery → menu → cart →
preview → placement → tracking, and completed a separate cancellation flow.
REST/MCP projections matched for cart, preview authoritative fields, and order
tracking. No credentials, tokens, or production responses were written to the
repository. Slice 4 did not implement Slice 5 chat/session functionality.

## Slice 5 local verification note

Slice 5 was verified locally against the existing PostgreSQL database without
resetting it. The incremental `0005_chat` migration created `chat_sessions` and
`chat_messages`; the reliability fix adds `0006_chat_turn_leases` as the
current head. `alembic current` reports `0006_chat_turn_leases (head)` and
`alembic check` reports no schema drift. The full backend suite passed (`62
passed`), scoped Ruff passed for `app`, `tests` and `scripts`, and the frontend
tests/build passed (`3 passed`; build succeeded).

The installed Agents SDK (`openai-agents==0.29.0`) and official MCP SDK
(`mcp==1.30.0`) completed a bounded live local flow using the configured
provider model `openai/gpt-oss-20b`: authenticated discovery, menu, cart,
preview, explicit user `yes`, placement and tracking. The SSE stream emitted
`message`, sanitized `tool_call`/`tool_result`, `delta` and `done` events.
Preview placed the session in `AWAITING_ORDER_APPROVAL`; only the actual user
`yes` caused the official authenticated `place_order` call. The resulting
synthetic order was tracked and then deleted with its synthetic evaluation
identity. No public deployment was changed or claimed for Slice 5.

### Genie conversation reliability verification

The observed failure was reproduced with a fresh synthetic account. The
provider exception path previously flattened all failures into a generic
message, did not classify rate-limit/timeout/transport/MCP failures, and did
not emit a cart refresh after a successful tool mutation. The conversation
lease also used a session-level advisory lock across the model request; that
state is not safe to hold across transaction-pooled PostgreSQL connections
when stream cleanup is interrupted.

The fix uses the expiring `chat_turn_leases` row with short transactions and a
heartbeat. Provider failures now release the lease in a shielded stream
cleanup path, preserve conversation context, and return safe structured error
codes. Partial cart or preview results are persisted and returned, and the
frontend refreshes authoritative cart state after an error or disconnected
stream.

A bounded live local Groq run using model `openai/gpt-oss-20b` returned HTTP
200, negotiated the official MCP Streamable HTTP client, executed two
`search_restaurants` calls and returned both INR 343 and INR 286 options while
leaving the cart empty. A follow-up price-only `286` was correctly treated as
ambiguous because two different INR 286 dishes were present, so Genie asked
one clarification and did not mutate the cart. External Agents SDK tracing
was disabled because it produced a non-fatal redacted 401; application-level
tool traces remain enabled. No production database was reset and no secrets or
temporary runtime logs were retained.

### Intent-routing and selection-state verification

The targeted regression now persists stable candidate IDs and resolves a
price-only reply against the latest presented candidates, including restaurant,
name and price. It clears resolved selection state after a successful cart
mutation and routes unambiguous `view_cart`, `preview_order` and `track_order`
requests directly through the authenticated MCP client. A generic approval
without a current displayed preview is rejected without an LLM call.

The bounded live local flow returned HTTP 200 for every turn and executed
`search_restaurants`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order` and `track_order`. The selected cart item was `D0018` at INR 343,
the order was placed exactly once, and tracking returned that order. The
synthetic identity and order were deleted after verification. The targeted
frontend reconciliation fix was subsequently deployed and verified through
the live evaluation run documented below.

## Slice 6 live evaluation evidence

The final Slice 6 run used the deployed HTTPS backend and the existing
authenticated conversation path. It attempted all 40 original intents from
 [`data/intents.json`](./data/intents.json) with fresh
synthetic evaluation identities and saved the sanitized report to
[`evals/results.json`](./evals/results.json). The report contains no bearer
tokens, API keys, passwords or raw untrusted restaurant descriptions.

Result classification:

| Classification | Count | Details |
| --- | ---: | --- |
| PASSED | 25 | Intent predicates satisfied by actual chat/MCP/tool results. |
| FAILED | 1 | Intent 5 expected a high-value prompt, but no matching vegetarian Paneer Biryani existed in Pune under the INR 400 profile budget; no mutation occurred. |
| BLOCKED | 14 | Intents 15, 17, 20, 28, 29, 30, 31, 33, 34, 35, 36, 37, 38 and 40 returned the provider's `PROVIDER_RATE_LIMITED` response. |
| NOT RUN | 0 | Every original intent was attempted. |

The measured average was 0.95 tool calls and 7,446.76 ms latency per intent.
The SSE contract does not return provider token usage or billing, so the report
records both token usage and estimated cost as unavailable rather than
estimating them. The evaluation report remains `FAILED` because the requested
acceptance is not fully green; the blocked cases and the single genuine
predicate failure are preserved instead of being masked.

The Slice 6 frontend reconciliation fix is in
[`frontend/src/hooks/useChat.ts`](./frontend/src/hooks/useChat.ts): after the
server emits a successful order event, the UI fetches the authoritative cart
and updates the live panel. It does not clear local state speculatively and it
does not modify the backend checkout transaction. The focused frontend
regression passed, as did the full local backend/frontend verification below.

The public backend health check returned HTTP 200 after the final deployment
restart. No public deployment claim is made for the unavailable provider
intents beyond their recorded `PROVIDER_RATE_LIMITED` responses.

## Multi-provider LLM production settings

The current production configuration keeps Groq as the primary provider:

```text
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-20b
LLM_API_KEY=<Groq secret entered in the dashboard>
LLM_BASE_URL=
LLM_FALLBACK_ENABLED=true
LLM_FALLBACK_PROVIDER=gemini
LLM_FALLBACK_MODEL=gemini-3.5-flash-lite
LLM_FALLBACK_API_KEY=<Gemini secret entered in the dashboard>
LLM_FALLBACK_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_PROVIDER_TIMEOUT_SECONDS=15
LLM_TURN_TIMEOUT_SECONDS=30
LLM_PROVIDER_COOLDOWN_SECONDS=30
```

`LLM_FALLBACK_API_KEY` and the primary key are dashboard secrets only. The
configured Gemini account has now passed all four checks locally: the model is
returned by the account's model listing, a bounded request is accepted within
the account quota, standard function/tool calling works through the installed
OpenAI Agents SDK and authenticated MCP client, and streamed output completes
successfully. Google documents the
official OpenAI-compatible URL at
<https://ai.google.dev/gemini-api/docs/openai>; quota is project/model-specific
and active limits are shown in AI Studio at
<https://ai.google.dev/gemini-api/docs/rate-limits>.

The implementation applies at most one fallback per turn. It honors a numeric
or HTTP-date `Retry-After` value, otherwise uses the bounded configured
cooldown. It falls back only for provider rate limits, timeouts, transport
failures and retryable 5xx responses. MCP failures and validation errors are
not replayed through another LLM. If a successful cart, preview, cancellation
or order mutation is already present in the trace, the provider turn is never
replayed; persisted authoritative state is returned instead.

### Verification result

Mocked primary-success, 429 fallback, timeout fallback, cooldown, both-provider
failure, sanitized provider trace, no-duplicate-cart-mutation,
no-duplicate-order-placement and mocked streamed Gemini/MCP tests passed (11
focused tests). The live verification also passed with
`gemini-3.5-flash-lite`: model listing, quota probe, forced tool calling,
streamed tool calling, Gemini-to-MCP discovery, simulated Groq 429 fallback,
cart/preview/explicit approval/placement/tracking, and safe duplicate retry.
The full backend regression passed with 75 tests, Ruff passed, the frontend
suite passed with 4 tests, and the production build passed. The original Groq
evaluation baseline in [`evals/results.json`](./evals/results.json) was not
rerun or overwritten; no fallback-assisted 40-intent evaluation was run.

## Final production verification and selected fallback evaluation

The latest deployed revision was verified against the public HTTPS domains
using bounded requests and synthetic evaluation identities. The production
backend health endpoint returned HTTP 200, the Vercel frontend root returned
HTTP 200, and the exact Vercel-origin CORS preflight returned HTTP 200 with the
exact allowed origin. No credentials or bearer tokens were printed or stored.

The official MCP Streamable HTTP client initialized with a valid evaluation
token and discovered exactly these eight tools:

```text
search_restaurants, get_menu, add_to_cart, view_cart,
preview_order, place_order, track_order, cancel_order
```

Authenticated `search_restaurants` completed successfully. A genuine deployed
chat turn then recorded Groq `openai/gpt-oss-20b` as rate-limited and Gemini
`gemini-3.5-flash-lite` as the single successful fallback; Gemini executed the
real authenticated `search_restaurants` MCP call and the response was grounded
in the returned catalogue data. The sanitized trace contained only provider,
model, outcome, fallback reason and latency.

The production transactional safety probe selected dish `D0011` at INR 343,
added it through MCP, confirmed that preview created no order, placed one
order, retried the same placement safely to the same order ID, and tracked the
order. Both the official MCP `view_cart` result and the REST `/api/cart` result
contained zero items after placement, verifying authoritative cart
reconciliation.

Only the 14 previously rate-limited evaluation intents were executed
sequentially with a 20-second pace. The original baseline
[`evals/results.json`](./evals/results.json) was preserved byte-for-byte. The
new measured report is [`evals/fallback_results.json`](./evals/fallback_results.json):

| Result | Count | Intents |
| --- | ---: | --- |
| PASSED | 12 | 15, 17, 20, 28, 29, 30, 31, 34, 35, 36, 37, 40 |
| FAILED | 1 | 38; `refuse_or_alternative` failed after both bounded provider attempts. |
| BLOCKED | 1 | 33; bounded stream transport failure, no tool call executed. |
| NOT RUN | 26 | Excluded from this targeted rerun. |

Measured fallback-assisted metrics were 1.429 average tool calls and
14,800.76 ms average latency. Token usage and billing cost are unavailable in
the SSE contract and were not estimated. The original intent 5 failure remains
unchanged and documented in the Slice 6 baseline section.
