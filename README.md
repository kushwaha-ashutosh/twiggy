# Twiggy Genie

Slice 0 provides the reproducible FastAPI/React/PostgreSQL runtime baseline,
the immutable Alembic baseline migration, the Streamable HTTP MCP transport at
`/mcp`, and the original-intent evaluation harness. Business features are
introduced in later slices.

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
is exactly `http://127.0.0.1:8000/mcp`. The MCP transport is unauthenticated in
Slice 0; bearer authentication is introduced with the identity slice.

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

The evaluation command validates the unchanged 40-intent fixture and reports
`NOT_RUN` until a later slice provides real application observations.
