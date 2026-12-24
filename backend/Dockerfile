FROM python:3.13-slim-bookworm

WORKDIR /app

RUN pip install --no-cache-dir uv==0.13.9

# Copy only dependency manifests first so dependency layers remain cacheable.
COPY backend/pyproject.toml backend/uv.lock /app/backend/
RUN uv sync --project /app/backend --locked --no-dev

# The repository root is the build context. The canonical data directory is
# copied explicitly so the startup seed can run in a clean deployment image.
COPY backend /app/backend
COPY data /app/data

WORKDIR /app/backend
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0

EXPOSE 8000

# Render supplies PORT at runtime. The wrapper runs migrations and the
# idempotent seed before starting the single Uvicorn process.
CMD ["uv", "run", "--locked", "python", "scripts/start_production.py"]
