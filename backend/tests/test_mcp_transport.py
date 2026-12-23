from fastapi import FastAPI
from fastapi.testclient import TestClient


def mcp_headers() -> dict[str, str]:
    return {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
    }


def initialize_payload() -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "slice0-test", "version": "0.1.0"},
        },
    }


def test_mcp_streamable_http_uses_exact_path_and_initializes(
    app: FastAPI, client: TestClient
) -> None:
    response = client.post("/mcp", headers=mcp_headers(), json=initialize_payload())

    assert response.status_code == 200
    payload = response.json()
    assert payload["jsonrpc"] == "2.0"
    assert payload["id"] == 1
    assert payload["result"]["serverInfo"]["name"] == "Twiggy Genie Slice 0"
    assert client.get("/mcp/mcp").status_code == 404


def test_mcp_streamable_http_rejects_unsupported_methods(
    app: FastAPI, client: TestClient
) -> None:
    assert client.get("/mcp", headers={"Accept": "text/event-stream"}).status_code == 405
    assert client.delete("/mcp").status_code == 405
