"""The HTTP surface of the skeleton: health, the fake search stream, input checks, CORS."""

import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas import DependencyStatus

FRONTEND_ORIGIN = "http://localhost:3000"


def make_settings() -> Settings:
    return Settings(
        _env_file=None,
        ai_mode="fake",
        frontend_origin=FRONTEND_ORIGIN,
        fake_token_delay_seconds=0,
        max_query_chars=50,
    )


async def all_up(_settings: Settings) -> DependencyStatus:
    return DependencyStatus(postgres="up", qdrant="up")


async def qdrant_down(_settings: Settings) -> DependencyStatus:
    return DependencyStatus(postgres="up", qdrant="down")


@pytest.fixture
def client() -> TestClient:
    """The API with fake AI and fake dependency checks, so tests need no running services."""
    return TestClient(create_app(make_settings(), dependency_checker=all_up))


def parse_sse(body: str) -> list[dict]:
    events = []
    for block in body.strip().split("\n\n"):
        data_line = next(
            line for line in block.split("\n") if line.startswith("data: ")
        )
        events.append(json.loads(data_line[len("data: ") :]))
    return events


def test_health_returns_the_standard_envelope(client):
    response = client.get("/api/health")

    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["error"] is None
    assert body["data"]["status"] == "ok"
    assert body["data"]["ai_mode"] == "fake"


def test_health_names_the_part_that_is_down():
    degraded_client = TestClient(
        create_app(make_settings(), dependency_checker=qdrant_down)
    )

    data = degraded_client.get("/api/health").json()["data"]

    assert data["status"] == "degraded"
    assert data["dependencies"] == {"postgres": "up", "qdrant": "down"}


def test_search_stream_can_end_with_an_error_event(client):
    response = client.post("/api/search", json={"query": "[fake-error]"})

    events = parse_sse(response.text)
    assert any(event["type"] == "error" for event in events)
    assert events[-1] == {"type": "done", "outcome": "error"}


def test_live_mode_says_clearly_that_the_pipeline_is_not_built():
    live_settings = Settings(
        _env_file=None,
        ai_mode="live",
        openai_api_key="test-key-not-real",
        frontend_origin=FRONTEND_ORIGIN,
    )
    live_client = TestClient(create_app(live_settings, dependency_checker=all_up))

    events = parse_sse(live_client.post("/api/search", json={"query": "hello"}).text)

    assert events[0]["type"] == "error"
    assert events[-1] == {"type": "done", "outcome": "error"}


def test_health_never_exposes_secrets(client):
    text = client.get("/api/health").text.lower()

    assert "password" not in text
    assert "api_key" not in text


def test_search_streams_tokens_and_ends_with_done(client):
    response = client.post("/api/search", json={"query": "hello"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert events[0]["type"] == "trace"
    assert sum(1 for event in events if event["type"] == "token") > 3
    assert events[-1] == {"type": "done", "outcome": "answered"}


def test_search_rejects_an_empty_query(client):
    response = client.post("/api/search", json={"query": "   "})

    body = response.json()
    assert response.status_code == 422
    assert body["success"] is False
    assert body["data"] is None
    assert "query" in body["error"].lower()


def test_search_rejects_a_query_that_is_too_long(client):
    response = client.post("/api/search", json={"query": "x" * 51})

    assert response.status_code == 422
    assert "50" in response.json()["error"]


def test_search_rejects_a_missing_query(client):
    response = client.post("/api/search", json={})

    assert response.status_code == 422
    assert response.json()["success"] is False


def test_cors_allows_the_frontend_origin(client):
    response = client.options(
        "/api/search",
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-user-id",
        },
    )

    assert response.headers.get("access-control-allow-origin") == FRONTEND_ORIGIN


def test_cors_does_not_allow_another_origin(client):
    response = client.options(
        "/api/search",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert "access-control-allow-origin" not in response.headers
