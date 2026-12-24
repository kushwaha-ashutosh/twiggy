# Stage 2C deployment

## Status

The deployment configuration is prepared for a Render free web service, Neon
PostgreSQL and a Vercel frontend. It is **not publicly deployed from this
workspace**: no authenticated Render/Vercel project sessions or production
Neon connection string were available, so public HTTP and MCP verification is
blocked and no deployment success is claimed.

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
head (`0002_identity_profiles_carts`) and then runs the canonical, idempotent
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

## Local evidence and current blocker

Before deployment preparation, the verified local application had:

- 120 restaurants, 3,000 dishes and 25 dishes per restaurant;
- current migration head `0002_identity_profiles_carts`;
- backend suite passing (`33 passed`) and Ruff passing;
- frontend tests passing (`1 passed`) and production build passing;
- live local Groq → authenticated MCP → PostgreSQL tool flow passing.

The remaining Stage 2C blocker is external deployment access: this workspace
has no authenticated Render or Vercel deployment session and no Neon production
connection URL. Until those are supplied, public endpoint verification is
`BLOCKED`, not `PASSED`.
