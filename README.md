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
