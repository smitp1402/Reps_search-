"""The HTTP surface: health, selection lists, the search stream, files, input checks."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.schemas import DependencyStatus
from app.main import create_app
from tests.pipeline_helpers import ScriptedClassifier, classified, make_engine

FRONTEND_ORIGIN = "http://localhost:3000"
VELDRA = "comp-veldra-001"


async def all_up(_settings: Settings) -> DependencyStatus:
    return DependencyStatus(postgres="up", qdrant="up")


async def qdrant_down(_settings: Settings) -> DependencyStatus:
    return DependencyStatus(postgres="up", qdrant="down")


def make_client(world, checker=all_up, result=None, **settings) -> TestClient:
    engine = make_engine(
        world,
        ScriptedClassifier(result or classified()),
        frontend_origin=FRONTEND_ORIGIN,
        max_query_chars=80,
        **settings,
    )
    return TestClient(create_app(engine.settings, checker, engine))


@pytest.fixture
def client(world) -> TestClient:
    return make_client(world)


def user_id(world, username: str) -> str:
    return world.db.execute(
        "SELECT id FROM users WHERE username = %s", [username]
    ).fetchone()[0]


def as_user(world, username: str) -> dict[str, str]:
    return {"X-User-Id": user_id(world, username)}


def parse_sse(body: str) -> list[dict]:
    events = []
    for block in body.strip().split("\n\n"):
        data_line = next(
            line for line in block.split("\n") if line.startswith("data: ")
        )
        events.append(json.loads(data_line[len("data: ") :]))
    return events


# --- health ---


def test_health_returns_the_standard_envelope(client):
    body = client.get("/api/health").json()

    assert body["success"] is True and body["error"] is None
    assert body["data"]["status"] == "ok"
    assert body["data"]["ai_mode"] == "fake"


def test_health_names_the_part_that_is_down(world):
    data = make_client(world, checker=qdrant_down).get("/api/health").json()["data"]

    assert data["status"] == "degraded"
    assert data["dependencies"] == {"postgres": "up", "qdrant": "down"}


# --- selection lists ---


def test_companies_are_listed(client):
    body = client.get("/api/companies").json()

    assert body["success"] is True
    assert len(body["data"]) == 5
    assert {"id", "name", "description"} == set(body["data"][0])


def test_users_of_a_company_are_active_users_only(client, world):
    listed = client.get(f"/api/companies/{VELDRA}/users").json()["data"]

    expected = world.db.execute(
        "SELECT count(*) FROM users WHERE company_id = %s AND is_active", [VELDRA]
    ).fetchone()[0]
    inactive = {
        row[0] for row in world.db.execute("SELECT id FROM users WHERE NOT is_active")
    }
    assert len(listed) == expected > 0
    assert not inactive & {user["id"] for user in listed}


def test_unknown_company_has_no_users(client):
    assert client.get("/api/companies/nope/users").json()["data"] == []


def test_me_describes_the_selected_user(client, world):
    data = client.get("/api/me", headers=as_user(world, "daphne-kyberon")).json()[
        "data"
    ]

    assert data["display_name"] == "Daphne Blake"
    assert data["plays"] == ["GridMaster: Powering the Machine"]
    assert data["submissions"] == 1


# --- who is asking ---


def test_search_without_a_user_is_rejected(client):
    response = client.post("/api/search", json={"query": "hello"})

    assert response.status_code == 401
    assert response.json() == {
        "success": False,
        "data": None,
        "error": "Select a user first.",
    }


def test_unknown_user_is_rejected(client):
    response = client.post(
        "/api/search", json={"query": "hello"}, headers={"X-User-Id": "nobody"}
    )

    assert response.status_code == 403


def test_inactive_user_is_rejected(client, world):
    inactive = world.db.execute(
        "SELECT id FROM users WHERE NOT is_active LIMIT 1"
    ).fetchone()[0]

    response = client.get("/api/me", headers={"X-User-Id": inactive})

    assert response.status_code == 403


def test_user_id_in_the_body_is_ignored(client, world):
    """Only the header counts. A user ID smuggled into the body changes nothing."""
    response = client.post(
        "/api/search",
        json={"query": "hello", "user_id": user_id(world, "aaron-veldra")},
    )

    assert response.status_code == 401


# --- the search stream ---


def test_search_streams_events_and_ends_with_done(client, world):
    response = client.post(
        "/api/search",
        json={"query": "What is the eradication rate for Streptococcus pneumoniae?"},
        headers=as_user(world, "aaron-veldra"),
    )

    events = parse_sse(response.text)
    kinds = [event["type"] for event in events]
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert "token" in kinds and "trace" in kinds and "citation" in kinds
    assert events[-1] == {"type": "done", "outcome": "answered", "tier": "grounded"}
    citation = next(event for event in events if event["type"] == "citation")
    assert citation["label"].startswith("[")
    assert citation["has_file"] is True


def test_off_topic_search_returns_the_boundary_text(world):
    client = make_client(world, result=classified("off_topic"))

    events = parse_sse(
        client.post(
            "/api/search",
            json={"query": "Tell me a joke"},
            headers=as_user(world, "aaron-veldra"),
        ).text
    )

    text = "".join(event["text"] for event in events if event["type"] == "token")
    assert text.startswith("I am a specialized search engine")
    assert events[-1]["tier"] == "search_boundary"


def test_empty_query_is_rejected(client, world):
    response = client.post(
        "/api/search", json={"query": "   "}, headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 422
    assert "empty" in response.json()["error"]


def test_too_long_query_is_rejected(client, world):
    response = client.post(
        "/api/search", json={"query": "x" * 81}, headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 422
    assert "too long" in response.json()["error"]


def test_missing_query_field_is_rejected(client, world):
    response = client.post(
        "/api/search", json={}, headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 422
    assert response.json()["success"] is False


def test_too_many_searches_are_slowed_down(world):
    client = make_client(world, result=classified("off_topic"), rate_limit_per_minute=2)
    headers = as_user(world, "aaron-veldra")

    codes = [
        client.post("/api/search", json={"query": "hi"}, headers=headers).status_code
        for _ in range(3)
    ]

    assert codes == [200, 200, 429]
    other = client.post(
        "/api/search", json={"query": "hi"}, headers=as_user(world, "belinda-veldra")
    )
    assert other.status_code == 200


# --- files behind citations ---


def test_pdf_of_an_assigned_play_can_be_opened(client, world):
    response = client.get(
        "/api/assets/ast-vel-001/file", headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_pdf_of_another_company_cannot_be_opened(client, world):
    response = client.get(
        "/api/assets/ast-vel-001/file", headers=as_user(world, "sophie-aetheris")
    )

    assert response.status_code == 404


def test_pdf_of_an_unassigned_play_of_the_same_company_cannot_be_opened(client, world):
    """belinda-veldra is in Veldra, but the Amproxin Play is not assigned to her."""
    response = client.get(
        "/api/assets/ast-vel-001/file", headers=as_user(world, "belinda-veldra")
    )

    assert response.status_code == 404


def test_file_without_a_user_is_rejected(client):
    assert client.get("/api/assets/ast-vel-001/file").status_code == 401


def test_unknown_asset_is_not_found(client, world):
    response = client.get(
        "/api/assets/..%2F..%2F.env/file", headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 404


# --- browser rules ---


def test_cors_allows_only_the_configured_frontend(client):
    allowed = client.options(
        "/api/search",
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-user-id",
        },
    )
    refused = client.options(
        "/api/search",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert allowed.headers["access-control-allow-origin"] == FRONTEND_ORIGIN
    assert "access-control-allow-origin" not in refused.headers


# --- answer feedback ---

FEEDBACK = {
    "question": "What is the eradication rate?",
    "answer": "94.2% [1].",
    "tier": "grounded",
    "citations": ["[amproxin_guide.pdf: Page 1 – Table 1]"],
    "vote": "up",
}


def saved_feedback(world, username: str) -> list[tuple]:
    return world.db.execute(
        "SELECT vote, correction, question, citations, company_id FROM answer_feedback"
        " WHERE user_id = %s ORDER BY created_at",
        [user_id(world, username)],
    ).fetchall()


def test_feedback_is_saved_for_the_user_and_their_company(world, client):
    before = len(saved_feedback(world, "aaron-veldra"))

    response = client.post(
        "/api/feedback",
        json={**FEEDBACK, "correction": "  It is 94.2% for adults.  "},
        headers=as_user(world, "aaron-veldra"),
    )

    assert response.status_code == 200
    assert response.json() == {"success": True, "data": {"saved": True}, "error": None}
    vote, correction, question, citations, company = saved_feedback(
        world, "aaron-veldra"
    )[before]
    assert (vote, correction, question) == (
        "up",
        "It is 94.2% for adults.",
        "What is the eradication rate?",
    )
    assert citations == FEEDBACK["citations"]
    assert company == VELDRA


def test_a_correction_alone_is_enough(world, client):
    body = {**FEEDBACK, "vote": None, "correction": "Use the newer table."}

    response = client.post(
        "/api/feedback", json=body, headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 200


@pytest.mark.parametrize(
    "change",
    [
        {"vote": None, "correction": None},
        {"vote": None, "correction": "   "},
        {"vote": "maybe"},
        {"correction": "x" * 1001},
        {"question": ""},
        {"answer": "x" * 5001},
        {"citations": ["x"] * 21},
        {"user_id": "someone-else"},
    ],
)
def test_bad_feedback_is_refused_and_nothing_is_saved(world, client, change):
    before = len(saved_feedback(world, "aaron-veldra"))

    response = client.post(
        "/api/feedback",
        json={**FEEDBACK, **change},
        headers=as_user(world, "aaron-veldra"),
    )

    assert response.status_code == 422
    assert response.json()["success"] is False
    assert len(saved_feedback(world, "aaron-veldra")) == before


def test_feedback_needs_a_known_user(world, client):
    assert client.post("/api/feedback", json=FEEDBACK).status_code == 401
    assert (
        client.post(
            "/api/feedback", json=FEEDBACK, headers={"X-User-Id": "nobody"}
        ).status_code
        == 403
    )


# --- voice input: speech to text ---


class StubTranscriber:
    def __init__(self, text: str = "What is the eradication rate?") -> None:
        self.text = text
        self.calls: list[tuple[int, str, str]] = []
        self.keywords: list[str] = []

    def transcribe(
        self, audio: bytes, file_name: str, content_type: str, keywords=()
    ) -> str:
        self.calls.append((len(audio), file_name, content_type))
        self.keywords = list(keywords)
        return self.text


def voice_client(world, transcriber=None, **settings):
    engine = make_engine(
        world,
        ScriptedClassifier(classified()),
        frontend_origin=FRONTEND_ORIGIN,
        **settings,
    )
    engine = replace(engine, transcriber=transcriber)
    return TestClient(create_app(engine.settings, all_up, engine))


def upload(audio: bytes = b"x" * 2000, kind: str = "audio/webm;codecs=opus"):
    return {"audio": ("speech.webm", audio, kind)}


def test_speech_becomes_text_for_a_known_user(world):
    stub = StubTranscriber("  What is the eradication rate?  ")
    client = voice_client(world, stub)

    response = client.post(
        "/api/transcribe", files=upload(), headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 200
    assert response.json()["data"] == {"text": "What is the eradication rate?"}
    assert stub.calls == [(2000, "question.webm", "audio/webm")]


def test_long_speech_text_is_cut_to_the_question_limit(world):
    client = voice_client(world, StubTranscriber("word " * 200), max_query_chars=80)

    response = client.post(
        "/api/transcribe", files=upload(), headers=as_user(world, "aaron-veldra")
    )

    assert len(response.json()["data"]["text"]) <= 80


@pytest.mark.parametrize(
    ("files", "status"),
    [
        (upload(b""), 422),
        (upload(b"x" * 2000, "text/plain"), 422),
        (upload(b"x" * 1_000_001), 413),
    ],
)
def test_bad_audio_is_refused_without_calling_the_model(world, files, status):
    stub = StubTranscriber()
    client = voice_client(world, stub, max_audio_bytes=1_000_000)

    response = client.post(
        "/api/transcribe", files=files, headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == status
    assert response.json()["success"] is False
    assert stub.calls == []


def test_a_far_too_big_upload_is_refused_before_it_is_read(world):
    stub = StubTranscriber()
    client = voice_client(world, stub, max_audio_bytes=1_000)

    response = client.post(
        "/api/transcribe",
        files=upload(b"x" * 200_000),
        headers=as_user(world, "aaron-veldra"),
    )

    assert response.status_code == 413
    assert response.json()["success"] is False
    assert stub.calls == []


def test_the_browser_can_read_the_too_big_refusal(world):
    client = voice_client(world, StubTranscriber(), max_audio_bytes=1_000)

    response = client.post(
        "/api/transcribe",
        files=upload(b"x" * 200_000),
        headers={**as_user(world, "aaron-veldra"), "Origin": FRONTEND_ORIGIN},
    )

    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == FRONTEND_ORIGIN


def test_refused_uploads_count_toward_the_voice_limit(world):
    stub = StubTranscriber()
    client = voice_client(world, stub, rate_limit_per_minute=1)
    headers = as_user(world, "aaron-veldra")

    first = client.post(
        "/api/transcribe", files=upload(kind="text/plain"), headers=headers
    )
    second = client.post("/api/transcribe", files=upload(), headers=headers)

    assert first.status_code == 422
    assert second.status_code == 429
    assert stub.calls == []


def test_voice_input_needs_a_known_user(world):
    stub = StubTranscriber()
    client = voice_client(world, stub)

    assert client.post("/api/transcribe", files=upload()).status_code == 401
    assert stub.calls == []


def test_voice_input_without_a_transcriber_says_it_is_off(world):
    client = voice_client(world, None)

    response = client.post(
        "/api/transcribe", files=upload(), headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 503
    assert "voice" in response.json()["error"].lower()


def test_a_failing_transcription_gives_a_safe_message(world):
    class Broken(StubTranscriber):
        def transcribe(self, audio, file_name, content_type, keywords=()):
            raise RuntimeError("secret upstream detail")

    client = voice_client(world, Broken())

    response = client.post(
        "/api/transcribe", files=upload(), headers=as_user(world, "aaron-veldra")
    )

    assert response.status_code == 502
    assert "secret" not in response.text


def test_the_speech_model_gets_only_the_users_own_names_as_hints(world):
    stub = StubTranscriber()
    client = voice_client(world, stub)

    client.post(
        "/api/transcribe", files=upload(), headers=as_user(world, "daphne-kyberon")
    )

    hints = " ".join(stub.keywords).lower()
    assert "gridmaster" in hints
    assert "amproxin" not in hints and "sentilink" not in hints
