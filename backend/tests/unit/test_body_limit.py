"""Uploads that are too big are refused before the body is read into the app."""

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.api.body_limit import BodySizeLimit

LIMITED_PATH = "/upload"
MAX_BYTES = 100


def make_client() -> tuple[TestClient, list[int]]:
    reached: list[int] = []
    app = FastAPI()

    @app.post(LIMITED_PATH)
    async def upload(request: Request) -> dict[str, int]:
        body = await request.body()
        reached.append(len(body))
        return {"size": len(body)}

    @app.post("/other")
    async def other(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    app.add_middleware(BodySizeLimit, path=LIMITED_PATH, max_bytes=MAX_BYTES)
    return TestClient(app), reached


def test_a_small_body_reaches_the_route():
    client, reached = make_client()

    response = client.post(LIMITED_PATH, content=b"x" * MAX_BYTES)

    assert response.status_code == 200
    assert reached == [MAX_BYTES]


def test_a_declared_big_body_is_refused_before_the_route():
    client, reached = make_client()

    response = client.post(LIMITED_PATH, content=b"x" * (MAX_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["success"] is False
    assert reached == []


def test_a_streamed_body_without_length_is_cut_off():
    client, reached = make_client()

    def chunks():
        for _ in range(5):
            yield b"x" * 60

    response = client.post(LIMITED_PATH, content=chunks())

    assert response.status_code == 413
    assert reached == []


def test_a_wrong_length_header_is_refused():
    client, reached = make_client()

    response = client.post(
        LIMITED_PATH, content=b"x", headers={"Content-Length": "not-a-number"}
    )

    assert response.status_code in (400, 413)
    assert reached == []


def test_other_paths_are_not_limited():
    client, _ = make_client()

    response = client.post("/other", content=b"x" * (MAX_BYTES * 3))

    assert response.status_code == 200
