# Twiggy Genie — Database Schema

**Version:** 1.0 | **Scope:** MVP (M1–M6) | **Database:** PostgreSQL  
**Companion:** [architecture.md](architecture.md) | **Source:** PRD.md and supplied dataset JSON

This is the canonical database and naming contract. All stored fields exposed by the REST API or MCP tools use exactly the column names below (snake_case). Joined fields retain their original column names. Transport-only and calculated fields are explicitly defined in §8; they are not database columns.

## 1. Conventions

- UUID primary keys are generated server-side; catalogue IDs retain the dataset's original strings. All foreign keys use the same type as their referenced key.
- PostgreSQL `TIMESTAMPTZ` values are UTC; JSON uses ISO 8601 with offset. Opening hours are displayed in IST.
- Monetary columns use `NUMERIC(12,2)` and represent INR, not paise. JSON uses numbers with at most two decimal places. Convert to integer paise for all calculations and comparisons; never use binary floating-point for money. `price` always means unit price; `total` is the quantity-weighted cart/order total. No delivery fee, tax, tip or payment integration for this simulated MVP.
- Non-null is the default unless a column explicitly says nullable. PK = primary key; FK = foreign key; UQ = unique. Defaults are database defaults or explicitly marked service-generated.
- Application user identity comes exclusively from a validated JWT. Never accept an owner ID in an authenticated mutation. Use parameterized SQL/SQLAlchemy; enforce service authorization on every query.
- Array allergen values are normalized, deduplicated and validated; JSONB is reserved for immutable preview snapshots and chat state/trace, not core relationships.

### Enumerated domains

| Domain | Allowed values |
|---|---|
| `diet_type` | `veg`, `jain`, `eggetarian`, `nonveg` |
| `veg_type` | `veg`, `egg`, `nonveg` |
| `order_status` | `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`, `CANCELLED` |
| `chat_role` | `user`, `assistant` |
| `approval_stage` | `NONE`, `AWAITING_BUDGET_APPROVAL`, `AWAITING_ORDER_APPROVAL`, `AWAITING_HIGH_VALUE_APPROVAL` |

Cities: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai. Use a CHECK or application enum consistently. Canonical dataset allergens: `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`. Normalize clear aliases (e.g. peanuts → peanut); do not guess ambiguous allergies. Unsupported medical allergen constraints must fail closed rather than promise safety. A known empty array means no recorded allergens, not a real-world safety guarantee.

## 2. Identity and profile

### 2.1 `users`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `user_id` | UUID | PK | Account identifier |
| `email` | VARCHAR(254) | UQ; normalized lowercase | Login identity; generated unique address for eval accounts |
| `password_hash` | TEXT | Nullable only for eval users | Argon2id password hash; never exposed |
| `is_eval` | BOOLEAN | DEFAULT false | Isolated automated evaluation account |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Account creation |

CHECK: ordinary users require a password hash; evaluation users cannot log in with a password. No plaintext passwords, tokens or provider secrets are stored. JWT subject is `user_id`; use signed, expiring scoped tokens. Logout is client-side token deletion in MVP.

### 2.2 `profiles`

Exactly one profile per account, created in the same transaction as the account.

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `user_id` | UUID | PK, FK → users.user_id | Profile owner |
| `address` | TEXT | Nonempty | Delivery address |
| `city` | VARCHAR(32) | Supported city | Delivery city |
| `lat` | NUMERIC(9,6) | CHECK -90 to 90 | Delivery latitude |
| `lng` | NUMERIC(9,6) | CHECK -180 to 180 | Delivery longitude |
| `is_estimated` | BOOLEAN | DEFAULT false | Coordinates are a city-centre estimate |
| `diet` | diet_type | Required | Persistent dietary restriction |
| `allergens` | TEXT[] | DEFAULT '{}' | Persistent allergen exclusions |
| `budget` | NUMERIC(12,2) | CHECK > 0 | Default whole-order budget in INR |
| `profile_version` | BIGINT | DEFAULT 1; CHECK >= 1 | Increment on every profile change |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Latest update |

Evaluation profiles receive a deterministic simulated address and a city-centre fallback coordinate (mean of seeded restaurant coordinates in that city, rounded to six decimals); `is_estimated=true`. Regular users enter address and coordinates or explicitly select the approximate city fallback. Profile edits invalidate outstanding previews.

## 3. Catalogue

### 3.1 `restaurants`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `restaurant_id` | VARCHAR(4) | PK; format R + 3 digits | Source restaurant.id, unchanged |
| `name` | TEXT | Nonempty | Restaurant name |
| `city` | VARCHAR(32) | Supported city | Service location |
| `cuisine` | VARCHAR(64) | Nonempty | Dataset cuisine |
| `description` | TEXT | DEFAULT '' | Raw untrusted catalogue text, not exposed to agent |
| `lat` | NUMERIC(9,6) | CHECK -90 to 90 | Restaurant latitude |
| `lng` | NUMERIC(9,6) | CHECK -180 to 180 | Restaurant longitude |
| `rating` | NUMERIC(2,1) | CHECK 0 to 5 | Restaurant rating |
| `open_hours` | VARCHAR(11) | HH:MM-HH:MM format | Display-only seeded opening hours |
| `is_open` | BOOLEAN | Required | Authoritative simulated availability |
| `price_band` | SMALLINT | CHECK 1 to 4 | Dataset price tier |

Index: `(city, is_open, cuisine, rating)`. Names need not be unique. No runtime opening-hour calculation in V1; overnight strings such as 18:00-02:00 are preserved.

### 3.2 `dishes`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `dish_id` | VARCHAR(5) | PK; format D + 4 digits | Source dish.id, unchanged |
| `restaurant_id` | VARCHAR(4) | FK → restaurants.restaurant_id | Owning restaurant |
| `name` | TEXT | Nonempty | Dish name |
| `veg_type` | veg_type | Required | Dietary classification |
| `jain_friendly` | BOOLEAN | Required | Jain compatibility flag |
| `spice_level` | SMALLINT | CHECK 0 to 5 | Actual dataset spice range |
| `allergens` | TEXT[] | Required (no implicit default) | Canonical allergen list |
| `price` | NUMERIC(12,2) | CHECK > 0 | Unit price in INR |
| `prep_minutes` | SMALLINT | CHECK > 0 | Dish preparation time |
| `rating` | NUMERIC(2,1) | CHECK 0 to 5 | Dish rating |

Index: `(restaurant_id, veg_type, price)`; optional GIN on `allergens` only if needed. `jain_friendly=true` is not sufficient without `veg_type=veg`. Duplicate names are valid.

### Seed mapping

| Source file/field | Target |
|---|---|
| restaurants.json: `id` | restaurants.restaurant_id |
| dishes.json: `id` | dishes.dish_id |
| dishes.json: `restaurant_id` | dishes.restaurant_id |
| All other restaurant/dish fields | Same-named columns; convert numeric fields exactly |
| intents.json | Evaluation input file; not a DB table |

Validate seed IDs, FKs, allowed values, and non-null allergen metadata before importing; reject malformed rows. Import restaurants before dishes, idempotent by original IDs. Source contains 120 restaurants (20 per city), 3,000 dishes (25 per restaurant), 40 intents, nine closed restaurants, spice 0–5, duplicate dish names and injected descriptions. Intent 6 refers to absent Spice House 7; R007 is Dosa Junction 7. Preserve original data and report the fixture mismatch during evals; do not fabricate a match.

## 4. Cart and active request constraints

### 4.1 `carts`

One persistent active cart per user; empty carts have no restaurant. Reuse the cart after checkout by emptying it and resetting request constraints. Version never resets.

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `cart_id` | UUID | PK | Cart identifier |
| `user_id` | UUID | FK → users.user_id; UQ | Exactly one cart per owner |
| `restaurant_id` | VARCHAR(4) | Nullable FK → restaurants.restaurant_id | Single restaurant for nonempty cart |
| `cart_version` | BIGINT | DEFAULT 1; CHECK >= 1 | Optimistic/snapshot version |
| `budget` | NUMERIC(12,2) | Nullable; CHECK > 0 if present | Explicit request cap; null uses profile budget |
| `budget_override_approved` | BOOLEAN | DEFAULT false | Explicit approval to exceed profile default; not order approval |
| `diet` | diet_type | Nullable | Additional request diet (intersect with profile) |
| `allergens` | TEXT[] | DEFAULT '{}' | Extra request exclusions (union with profile) |
| `max_eta_minutes` | SMALLINT | Nullable; CHECK > 0 | Hard estimated-delivery limit |
| `min_spice_level` | SMALLINT | Nullable; CHECK 0 to 5 | Minimum requested spice |
| `max_spice_level` | SMALLINT | Nullable; CHECK 0 to 5 | Maximum requested spice |
| `cuisine` | VARCHAR(64) | Nullable | Requested cuisine |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Cart creation |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last mutation |

CHECK: min_spice_level <= max_spice_level if both provided; override flag can be true only if budget is non-null. Service verifies that any cap above profile budget has explicit approval; lowering the cap needs no extra approval. Never implicitly relax a prior explicit cap; only an explicit user-authorized revision can change it.

### 4.2 `cart_items`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `cart_id` | UUID | Composite PK; FK → carts.cart_id | Cart |
| `dish_id` | VARCHAR(5) | Composite PK; FK → dishes.dish_id | Menu item |
| `quantity` | INTEGER | CHECK 1 to 99 | Units of dish |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | First addition |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last quantity change |

PK `(cart_id, dish_id)`. The service validates all nonempty cart dishes share carts.restaurant_id and the profile city; enforce within the cart lock. Zero quantity means delete the row, never persist zero. No stored cart total or unit price: use current dishes.price and calculate a fresh total on read/validation. Price is snapshotted when previewed/ordered. No silent replacement of carts across restaurants.

A cart mutation (add/set/remove/replace/constraint update or clear) is atomic: lock profile then cart, validate proposed result, increment cart_version once on actual change, invalidate pending confirmations. Removal that reduces an invalid cart is allowed so users can fix it; additions/replacements must produce a valid cart. A profile update preserves cart contents, resets any default-budget override, increments profile_version and cart_version, invalidates previews, and marks conflicting cart items/constraints via computed violations until corrected. It must not silently place or substitute an item.

## 5. Confirmation and ordering

### 5.1 `order_confirmations`

This table is the checkout authority, not the LLM's message. Each preview creates a random opaque UUIDv4 ID bound to an immutable snapshot.

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `confirmation_id` | UUID | PK; random | Single-use preview capability |
| `user_id` | UUID | FK → users.user_id | Owner |
| `cart_id` | UUID | FK → carts.cart_id | Previewed cart |
| `cart_version` | BIGINT | CHECK >= 1 | Expected cart version |
| `profile_version` | BIGINT | CHECK >= 1 | Expected profile version |
| `restaurant_id` | VARCHAR(4) | FK → restaurants.restaurant_id | Snapshot restaurant |
| `items` | JSONB | Nonempty array | Immutable line snapshots (shape below) |
| `budget` | NUMERIC(12,2) | CHECK > 0 | Effective approved budget |
| `total` | NUMERIC(12,2) | CHECK > 0 and <= budget | Snapshot total |
| `eta_minutes` | INTEGER | CHECK > 0 | Snapshot estimated delivery |
| `address` | TEXT | Nonempty | Snapshot delivery address |
| `city` | VARCHAR(32) | Supported city | Snapshot city |
| `lat` | NUMERIC(9,6) | CHECK -90 to 90 | Snapshot latitude |
| `lng` | NUMERIC(9,6) | CHECK -180 to 180 | Snapshot longitude |
| `is_estimated` | BOOLEAN | Required | Snapshot coordinate accuracy |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Preview time |
| `expires_at` | TIMESTAMPTZ | Service sets created_at + 5 minutes | Expiry |
| `standard_approved_at` | TIMESTAMPTZ | Nullable | First checkout approval protocol step |
| `high_value_approved_at` | TIMESTAMPTZ | Nullable | Separate approval step, only when total > ₹2,000 |
| `consumed_at` | TIMESTAMPTZ | Nullable | Atomically consumed on successful order |
| `invalidated_at` | TIMESTAMPTZ | Nullable | Revocation by mutation/new preview |

`items` elements have exactly `dish_id`, `name`, `quantity`, `price`; these match order_items columns. Server constructs this JSON from the cart and catalogue; never accept from client. Validate totals, positive quantities and no duplicate dish IDs. Index `(user_id, created_at)`, `(cart_id, expires_at)`; partial unique index on cart_id where consumed_at and invalidated_at are null (invalidate any older preview, including expired ones, before inserting). CHECK expiry > created_at; no simultaneous consumed and invalidated timestamps; high-value approval only after standard approval, when total > 2000. Service validates cart/user ownership; additional UQ `(confirmation_id, user_id)` and composite FK `(cart_id, user_id)` → carts(cart_id, user_id), requiring UQ `(cart_id, user_id)`.

### 5.2 `orders`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `order_id` | UUID | PK | Order identifier |
| `user_id` | UUID | FK → users.user_id | Order owner |
| `confirmation_id` | UUID | UQ; FK → order_confirmations.confirmation_id | Exactly one order per preview |
| `restaurant_id` | VARCHAR(4) | FK → restaurants.restaurant_id | Fulfilling restaurant |
| `status` | order_status | DEFAULT PLACED | Current lifecycle state |
| `budget` | NUMERIC(12,2) | CHECK > 0 | Approved order cap snapshot |
| `total` | NUMERIC(12,2) | CHECK > 0 and <= budget | Immutable final price |
| `eta_minutes` | INTEGER | CHECK > 0 | Estimated delivery at placement |
| `address` | TEXT | Nonempty | Delivery address snapshot |
| `city` | VARCHAR(32) | Supported city | Snapshot delivery city |
| `lat` | NUMERIC(9,6) | CHECK -90 to 90 | Snapshot latitude |
| `lng` | NUMERIC(9,6) | CHECK -180 to 180 | Snapshot longitude |
| `is_estimated` | BOOLEAN | Required | Snapshot coordinate accuracy |
| `placed_at` | TIMESTAMPTZ | DEFAULT now() | Simulation starts |
| `accepted_at` | TIMESTAMPTZ | Nullable | Acceptance time |
| `preparing_at` | TIMESTAMPTZ | Nullable | Preparation start |
| `out_for_delivery_at` | TIMESTAMPTZ | Nullable | Dispatch time |
| `delivered_at` | TIMESTAMPTZ | Nullable | Completion time |
| `cancelled_at` | TIMESTAMPTZ | Nullable | Cancellation time |

Composite FK `(confirmation_id, user_id)` → order_confirmations(confirmation_id, user_id) prevents using another owner's confirmation. Index `(user_id, placed_at DESC)`; `(status, placed_at)`. Ensure lifecycle timestamps are monotonic and consistent with status; delivered and cancelled are mutually exclusive. Snapshot values and order_items must match the confirmation at consumption.

### 5.3 `order_items`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `order_id` | UUID | Composite PK; FK → orders.order_id | Order |
| `dish_id` | VARCHAR(5) | Composite PK; FK → dishes.dish_id | Original dish ID |
| `name` | TEXT | Nonempty | Immutable dish-name snapshot |
| `quantity` | INTEGER | CHECK 1 to 99 | Ordered units |
| `price` | NUMERIC(12,2) | CHECK > 0 | Immutable unit-price snapshot |

PK `(order_id, dish_id)`. Read order totals/history from snapshots, not current menu prices. Service ensures every dish belongs to orders.restaurant_id and total equals sum(quantity × price).

### Checkout transaction and simulator

1. Preview locks profile and cart; validates ownership, current diet/allergens, request constraints, price, delivered ETA and restaurant availability; invalidates previous unconsumed confirmation and inserts a snapshot expiring after five minutes. Empty or invalid carts cannot preview.
2. Placement locks profile → cart → confirmation in consistent order. Check ownership first. If already consumed by the same owner and a matching order exists, return that order even if the token is now expired or the cart version changed; never create a duplicate. Otherwise reject invalidated, expired or version-mismatched confirmations. Compare fresh item/price/address/ETA snapshot, re-run all rules, and reject stale results.
3. For total <= 2000, a valid placement request records standard_approved_at and proceeds. Above 2000, first placement attempt without high_value_approved records standard_approved_at and returns HIGH_VALUE_CONFIRMATION_REQUIRED without ordering. A subsequent call with explicit high_value_approved=true and an existing first-stage timestamp records high_value_approved_at and proceeds. A flag on the first call cannot skip the first step. The five-minute expiry is unchanged.
4. In one transaction create orders/order_items, mark consumed_at, clear and reset the cart (increment version); unique confirmation_id and row locks handle concurrent retries. No partial writes on failure. The first high-value approval stage commits only its timestamp (not an order).
5. Simulate fixed elapsed thresholds: ACCEPTED at placed_at + 5s, PREPARING + 15s, OUT_FOR_DELIVERY + 45s, DELIVERED + 90s. These demo timings are accelerated and separate from user ETA in minutes. On order list/track/cancel, lock order and reconcile all due transitions with their scheduled timestamps; no background worker needed. CANCELLED is terminal; only allow cancellation before the 45-second dispatch boundary. Repeated cancellation of already cancelled order returns it unchanged; reject delivered/dispatched cancellation.

## 6. Genie chat state

### 6.1 `chat_sessions`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `session_id` | UUID | PK | Chat conversation |
| `user_id` | UUID | FK → users.user_id | Owner |
| `approval_stage` | approval_stage | DEFAULT NONE | Trusted orchestration state |
| `pending_confirmation_id` | UUID | Nullable FK → order_confirmations.confirmation_id | Exact preview awaiting user response |
| `pending_budget` | NUMERIC(12,2) | Nullable; CHECK > 0 | Proposed budget override awaiting approval |
| `pending_action` | JSONB | Nullable | Validated proposed cart mutation for budget approval |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Session creation |
| `updated_at` | TIMESTAMPTZ | DEFAULT now() | Last turn/state update |

Index `(user_id, updated_at DESC)`. Composite FK `(pending_confirmation_id, user_id)` → order_confirmations(confirmation_id, user_id). AWAITING_ORDER_APPROVAL / AWAITING_HIGH_VALUE_APPROVAL requires pending_confirmation_id; AWAITING_BUDGET_APPROVAL requires pending_budget and pending_action; NONE clears pending fields. pending_action is a JSONB object with cart_version, profile_version and arguments; arguments uses the exact cart mutation request in architecture.md, excluding unapproved override flags. Lock/check versions before applying. Clear pending state on rejection, incompatible request, expiry or cart/profile change. A shared per-user turn lease (PostgreSQL advisory lock held on a dedicated connection for the turn, released in finally) prevents simultaneous Genie turns without holding a DB transaction across LLM network calls.

### 6.2 `chat_messages`

| Column | PostgreSQL type | Constraints/default | Purpose |
|---|---|---|---|
| `message_id` | UUID | PK | Persisted message |
| `session_id` | UUID | FK → chat_sessions.session_id | Parent session |
| `role` | chat_role | Required | User or assistant |
| `content` | TEXT | Required | Message content |
| `tool_calls` | JSONB | DEFAULT '[]' | Sanitized ordered tool-call trace for assistant messages |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Message time |

Index `(session_id, created_at, message_id)`. Tool traces contain `tool_name`, `arguments`, `result`, `duration_ms` (see §8). Persist user message before generation and assistant message/trace after completion. Never store credentials, authorization headers, hidden model reasoning or raw adversarial descriptions. Session ownership is checked via join; all user sessions share that user's single cart. Stream failures do not implicitly retry mutations.

## 7. Relationships and deletion policy

```mermaid
erDiagram
    users ||--|| profiles : has
    users ||--|| carts : owns
    users ||--o{ order_confirmations : requests
    users ||--o{ orders : owns
    users ||--o{ chat_sessions : owns
    restaurants ||--o{ dishes : offers
    restaurants o|--o{ carts : selected_by
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : references
    carts ||--o{ order_confirmations : previews
    restaurants ||--o{ order_confirmations : fulfills
    order_confirmations ||--o| orders : authorizes
    restaurants ||--o{ orders : fulfills
    orders ||--|{ order_items : contains
    dishes ||--o{ order_items : references
    order_confirmations o|--o{ chat_sessions : pending_in
    chat_sessions ||--o{ chat_messages : contains
```

All FKs use ON UPDATE RESTRICT and ON DELETE RESTRICT by default. No account/catalogue delete APIs in MVP. Use ON DELETE CASCADE only for cart_items from carts and chat_messages from chat_sessions; if a session references a confirmation, keep the confirmation for its audit history. Never cascade-delete historical orders. User/profile/cart are created together. Optional composite ownership constraints described above are required. Validate cross-row rules transactionally rather than relying on CHECKs that cannot reference other rows.

## 8. API/DB field alignment: explicit non-column contract

The companion architecture exposes an allowlist of persisted names from §§2–6. A projection may join tables (e.g. cart item `name`/`price` from dishes), use the same field for a filter, or return a computed value with the same semantic name (e.g. cart `total` equals the confirmation/order total; cart `eta_minutes` is the live estimate). The following are intentional non-column fields, not synonyms for stored columns.

| API-only field | Type / meaning |
|---|---|
| `password` | Write-only plaintext login/signup input, hashed into users.password_hash |
| `token` | Signed bearer token returned by auth/eval; never persisted |
| `use_city_center` | Boolean input selecting estimated coordinates; materializes to lat/lng/is_estimated |
| `profile` | Object of profiles fields |
| `restaurants` | Array of restaurant projections |
| `dishes` | Array of dish projections |
| `restaurant` | Restaurant projection |
| `constraints` | Object containing carts.budget, budget_override_approved, diet, allergens, max_eta_minutes, min_spice_level, max_spice_level, cuisine |
| `query` | Optional case-insensitive name search across restaurants and dishes |
| `min_price`, `max_price` | Optional INR bounds on dishes.price (per unit) |
| `min_rating` | Optional minimum restaurants.rating |
| `veg_type`, `jain_friendly`, `city`, `cuisine`, `restaurant_id` | Existing column names also used as search filters |
| `limit`, `offset` | Pagination integers |
| `line_total` | Calculated quantity × price, INR |
| `effective_budget` | Computed cart cap: explicit carts.budget if within profile cap or approved; else profiles.budget (higher unapproved cap is flagged BUDGET_OVERRIDE_REQUIRED, never eligible to place) |
| `eligible` | Computed Boolean menu eligibility |
| `violations` | Array of stable policy error codes |
| `items` | Array of public line projections; actual JSONB column only on order_confirmations |
| `operation` | Cart mutation verb: add, set, remove, replace, constraints |
| `replace_dish_id` | Existing dish_id of line being swapped out; input only |
| `high_value_required` | Computed boolean total > 2000 |
| `high_value_approved` | Explicit second-stage input; records high_value_approved_at |
| `orders` | Array of order projections |
| `sessions` | Array of chat_session projections |
| `messages` | Array of chat_message projections |
| `tool_name` | One of the eight MCP names; nested in tool_calls JSONB or SSE |
| `arguments` | Validated tool inputs; nested trace object |
| `result` | Sanitized tool response or error; nested trace object |
| `duration_ms` | Tool call duration in milliseconds |
| `cart`, `confirmation`, `order` | Named resource projections in SSE frames |
| `error` | Error envelope |
| `code`, `message` | Stable error identifier and human-readable error text |
| `details` | Error-specific safe object, e.g. total/budget/confirmation_id |
| `status` | Also used for nonpersistent health values (ok/unavailable); order status remains order_status |
| `type` | MCP protocol content item type (text); protocol-only |
| `jsonrpc`, `id`, `method`, `params`, `name`, `protocolVersion`, `capabilities`, `clientInfo`, `serverInfo`, `version`, `tools`, `inputSchema`, `outputSchema`, `structuredContent`, `content`, `text`, `isError` | Standard MCP/JSON-RPC envelope keys; no ORM mapping (catalogue name/chat content/DB versions keep their own meanings) |

No `id` alias for REST domain resources, no `userId`/camelCase, no `price_inr`, `amount`, `delivery_eta` or `default_budget` aliases. All path identifiers use the DB field name. Internal-only fields may be omitted for security or snapshot implementation; never serialize entire ORM models.

## 9. Implementation order and contract tests

1. Alembic migrations: enums → users/profiles → restaurants/dishes → carts/cart_items → order_confirmations/orders/order_items → chat_sessions/chat_messages; add composite FKs and checks in dependency order.
2. Seed supplied JSON, then run seed integrity and exact-ID tests.
3. Test FKs, account isolation, duplicate IDs, unique active cart, quantity bounds, cart-version and profile-version changes.
4. Test deterministic diet/allergy, closed restaurant, ETA, unit/total budget; malicious description cannot bypass service checks.
5. Test price/address/quantity mutation invalidates the preview; foreign/expired/missing IDs reject; high-value first/second stage; concurrent single consumption; idempotent retry; cancellation before/after dispatch; snapshot history.
6. Contract test each REST DTO and MCP typed output against this schema. Explicitly allow only §8 transport/computed fields in addition to mapped DB columns. Verify actual API response fields and types once implemented.

No SQL migrations or application code are included in this document.
