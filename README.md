# Twiggy Genie

The current repository contains the verified FastAPI/React/PostgreSQL runtime,
incremental Alembic migrations, authenticated discovery and Streamable HTTP
MCP transport at `/mcp`. Deployment preparation for this stage is documented
separately; later commerce features remain out of scope.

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
