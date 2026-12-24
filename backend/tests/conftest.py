import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db import SessionFactory  # noqa: E402
from app.security import rate_limiter  # noqa: E402
from scripts.seed import load_catalogue_files, seed_catalogue  # noqa: E402


@pytest.fixture
def app():
    from app.main import create_app

    app = create_app()

    yield app
    app.dependency_overrides.clear()


@pytest.fixture
def client(app) -> TestClient:
    with TestClient(app, base_url="http://127.0.0.1:8000") as test_client:
        yield test_client


@pytest.fixture
async def seeded_catalogue():
    async with SessionFactory() as session:
        await seed_catalogue(session, load_catalogue_files())
        yield session


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    rate_limiter.reset()
    yield
    rate_limiter.reset()
