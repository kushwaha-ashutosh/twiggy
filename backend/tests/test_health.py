from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_db


class HealthySession:
    async def execute(self, _statement: object) -> None:
        return None


class UnavailableSession:
    async def execute(self, _statement: object) -> None:
        raise SQLAlchemyError("test database outage")


def override_db(session: object):
    async def dependency() -> AsyncIterator[object]:
        yield session

    return dependency


def test_health_returns_ok_when_database_check_succeeds(
    app: FastAPI, client: TestClient
) -> None:
    app.dependency_overrides[get_db] = override_db(HealthySession())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_database_unavailable_without_leaking_details(
    app: FastAPI, client: TestClient
) -> None:
    app.dependency_overrides[get_db] = override_db(UnavailableSession())

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "SERVICE_UNAVAILABLE",
            "message": "The database is unavailable.",
            "details": {},
        }
    }
