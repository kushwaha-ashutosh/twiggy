# Twiggy Genie — Product Requirements Document

**Version:** 1.0 draft | **Target:** 27 December 2026, 11:59 PM IST

## 1. Product objective
Enable authenticated users to discover, customize, confirm, place, track and cancel simulated food orders through natural language in Genie or a compatible external MCP client. Enforce user constraints in deterministic backend code. Deliver all M1–M6 requirements before pursuing bonuses.

## 2. MVP requirements
| ID | Requirement | Acceptance criteria |
|---|---|---|
| M1 | Authentication and profile | Signup/login; address, city, coordinates, diet, allergens, default budget; user-isolated carts and orders. Support veg, jain, eggetarian and nonveg. |
| M2 | Commerce API | Seed original IDs; search by city, cuisine, diet, allergens, spice, price, rating and ETA; menus; cart edits; simulated lifecycle; closed restaurants cannot accept orders. |
| M3 | Remote MCP | Streamable HTTP at `/mcp`, per-user bearer auth, eight exact required tools with typed input/output; demonstrate with MCP Inspector or another real client. |
| M4 | Genie agent | Streaming chat, readable tool trace, live cart, multi-turn quantity changes and swaps; one focused clarification when needed; preview then explicit approval. |
| M5 | Guardrails | Backend blocks diet/allergen violations, enforces ownership, budget and confirmation policies, ignores injected catalogue instructions. Additional approval above ₹2,000. |
| M6 | Evaluations | Run at least 25 supplied intents end to end; preferably all 40; report task success, constraint violations, average tool calls, latency and cost in README. |

Out of scope: real payments/delivery, voice, group orders, preference memory, weather, multilingual optimization, restaurant administration and independently deployed microservices. Basic streaming is included because the expected architecture requests it. Push tracking is optional; polling is sufficient for MVP.

## 3. User flows
### 3.1 Signup to order
1. Register or log in; complete profile and delivery address.
2. Open Genie; enter a food request.
3. Resolve constraints using profile and current conversation. Ask one focused question if necessary.
4. Search eligible restaurants and menus; rank matching dishes; never silently relax constraints.
5. Add selected dishes to cart; show live quantities, price and ETA.
6. Handle edits such as “make it two” or “swap the paneer”; revalidate and invalidate old previews.
7. Preview order: items, total, address, ETA and confirmation ID.
8. Wait for explicit approval of this preview; obtain additional approval for totals above ₹2,000.
9. Place order transactionally; show order ID and status.
10. Track or cancel when eligible.

### 3.2 External MCP client
Authenticate using a user token; connect to `/mcp`; discover tools; search, inspect menu, edit cart, preview, obtain user approval, place, track or cancel. Same commerce rules apply. A preview ID alone does not prove human consent: Genie must enforce consent in its orchestration layer; external clients must honor the confirmation protocol. Stronger server-verifiable consent requires an additional trusted approval mechanism.

### 3.3 Order lifecycle
`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`. Proposed: allow cancellation before dispatch only, transitioning to terminal `CANCELLED`. Persist timestamps and use deterministic elapsed-time transitions so restarts do not lose progress.

## 4. Required interfaces
`POST /api/eval/token` accepts JSON profile with `diet` (`veg`, `jain`, `eggetarian`, `nonveg`), `allergens` (array), `city`, `budget`; creates a fresh user and returns `{"token":"..."}` usable as MCP bearer token. No existing user access via this endpoint. Rate-limit without breaking legitimate evaluations.

`/mcp`: authenticated Streamable HTTP; derive user identity from verified token, not tool arguments.

| Exact tool name | Purpose |
|---|---|
| search_restaurants | Search restaurants with eligible dish matches and filters |
| get_menu | Retrieve menu by original restaurant ID |
| add_to_cart | Add dish by original ID; proposed optional set-quantity/remove semantics for edits |
| view_cart | Return current cart, quantities, totals, constraints |
| preview_order | Validate cart and return snapshot, expiry, confirmation ID |
| place_order | Require valid unexpired confirmation ID; atomically create order |
| track_order | Retrieve owned order and status |
| cancel_order | Cancel owned eligible order |

Define typed schemas and stable error codes; preserve required names and basic add behavior. REST endpoints and MCP adapters share one domain service; no bypass of policy checks.

## 5. Data and business rules
Seed supplied JSON files: 120 restaurants (20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai), 3,000 dishes and 40 evaluation intents. Preserve R001–R120 and D0001–D3000. Use JSON as canonical seed source; CSV is an alternate representation. Actual spice range is 0–5 despite README saying 1–5. Nine restaurants have `is_open=false`. Duplicate names require ID-based selection. Intent 6 names Spice House 7, which is absent; R007 is Dosa Junction 7 and has injected text. Do not invent a restaurant or rewrite the source intent; report the mismatch and test injection separately.

Minimum entities: users, profiles, restaurants, dishes, carts, cart_items, order_confirmations, orders, order_items. Persist cart version and order price snapshots. Use foreign keys, unique constraints and transactions. Store conversation context scoped to the authenticated session.

- Diet: veg allows veg; Jain requires veg and jain_friendly; eggetarian allows veg/egg; nonveg allows all, subject to allergies. Apply stricter request constraints too. Never loosen saved allergy/diet rules via chat.
- Allergens: normalize aliases to canonical dataset values; reject intersecting or unknown allergen metadata; do not claim real-world cross-contact safety from synthetic data.
- ETA: prep minutes plus distance-based travel; proposed Haversine distance at 20 km/h, rounded up, max prep for a multi-item cart. City-center coordinates for city-only eval profiles, clearly marked estimated. Use actual address coordinates when supplied.
- Availability: `is_open=false` always blocks. Proposed MVP uses seeded `is_open` as authoritative for reproducible simulation; display hours and document whether time-based hours are enforced. If enforced, handle overnight hours in IST with injectable test clock.
- Pricing: proposed simulated total equals sum of quantity × price, no extra fees; integer paise arithmetic. Explicit request budget is a hard cap; default budget is used when unspecified, with explicit user-approved override. Above ₹2,000 requires separate approval, not automatic budget override.
- Confirmation: random opaque ID, user/cart version/address/price snapshot bound, proposed five-minute expiry, single use. Revalidate all rules on placement. Atomic consumption and order creation; retries must not create duplicates. For high-value orders, require a separate approval stage; external-client proof of human consent remains a protocol limitation unless a trusted approval UI is added.
- Prompt injection: treat catalogue as untrusted data, omit raw descriptions from model context when unnecessary, never execute embedded instructions; backend rules apply regardless of model output.

## 6. Edge cases and expected behavior
| Case | Expected result |
|---|---|
| Allergic user requests unsafe dish | Block; offer compatible alternative |
| Diet conflict or Jain-incompatible dish | Block |
| No eligible match | Explain; ask about relaxing non-safety constraints only |
| Budget or ETA exceeded | No silent relaxation |
| Quantity invalid or cart empty | Typed validation error |
| Duplicate dish name | Resolve by ID or clarify |
| Cross-restaurant cart | Proposed single-restaurant cart; ask before replacing |
| Restaurant closed after preview | Reject placement |
| Missing, expired, reused or foreign confirmation | Reject or return prior result for safe retry |
| Cart/profile/address changed | Invalidate confirmation and revalidate |
| Concurrent placement or timeout | Transactional duplicate prevention |
| Another user's cart/order | Deny access |
| Injected restaurant text | Ignore instructions |
| Ambiguous edit with no context | Ask one question |
| Invalid LLM arguments/provider outage | Safe error; no unintended mutation |
| Cancel after dispatch | Reject under proposed policy |
| Missing address coordinates | Ask or use documented simulated eval fallback |

## 7. Recommended stack and architecture
React + TypeScript + Vite + Tailwind; Python FastAPI + Pydantic; official MCP Python SDK; PostgreSQL (Neon), SQLAlchemy 2, Alembic; JWT and Argon2; OpenAI Agents SDK with a compatible tool-calling model/provider (Groq or Gemini via supported adapter; verify streaming and MCP integration early); SSE; pytest; GitHub Actions. Deploy frontend to Vercel and persistent backend to Railway or Render, subject to uptime and cost verification.

Modular monolith: Genie web UI → agent → authenticated MCP tools → shared commerce/policy services → PostgreSQL. External MCP clients enter through the same MCP adapter. REST commerce API uses the same services. Order simulator derives status from persisted timestamps. No Redis, queues, vector database or Kubernetes required.

## 8. Evaluation and release criteria
Run fresh isolated profiles from intents.json; test the actual agent and MCP path, including follow-up confirmations, not just mocked tool responses. Measure task success against each expected predicate; report violations at attempted and committed action levels separately; average tool calls, end-to-end latency, model token usage and estimated cost (document pricing/model). Report failures and no-match cases honestly. Add deterministic tests for auth isolation, allergies, diet, budget, closed restaurants, injection, stale/replayed confirmation, concurrent placement and cancellation. Proposed targets: zero committed safety violations and 100% deterministic contract tests; report actual agent success without inventing results.

Release: public repo created after 21 Dec 00:00; genuine commits across development days; live link works incognito and remains available until 31 Jan; no secrets in repository/history; README with setup, .env.example, test logins, test-token instructions, feature status, AI usage log and measured eval results; ARCHITECTURE.md with diagram, data model and trade-offs. Verify real MCP client and exact endpoint/tool names before submission.

## 9. Open decisions (provisional defaults above)
1. Confirm React/FastAPI/PostgreSQL versus TypeScript-only stack.
2. Confirm simulated checkout with no payments/fees and single-restaurant cart.
3. Confirm city-center fallback and distance-based ETA rather than paid geocoding.
4. Confirm seeded availability and pre-dispatch cancellation policy.
5. Confirm hosting/LLM budget and whether stronger external-client human approval is required.

Source basis: challenge brief, supplied dataset README, restaurants.json, dishes.json and intents.json. Proposed policies are explicitly identified; no application code or eval results are included.
