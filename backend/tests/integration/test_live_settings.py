"""Settings changed while the application runs: saved values, validation, reset."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.db.connection import apply_schema
from app.db.live_settings import (
    LiveSettings,
    current_values,
    defaults_of,
    effective_settings,
    reset,
    save,
    view,
)
from app.main import create_app
from app.pipeline.orchestrator import answer_events
from tests.integration.test_api import all_up, as_user, parse_sse
from tests.integration.test_router import scope_of
from tests.pipeline_helpers import (
    ScriptedClassifier,
    classified,
    make_engine,
    settings_for_tests,
)

SETTINGS = settings_for_tests()
NEW_BOUNDARY = "Sorry, I only answer questions about your Reps materials."


def changed(**values) -> LiveSettings:
    return defaults_of(SETTINGS).model_copy(update=values)


@pytest.fixture
def tables(db):
    apply_schema(db)
    return db


# --- the store ---


def test_without_saved_values_the_defaults_apply(tables):
    assert current_values(tables, SETTINGS) == defaults_of(SETTINGS)
    assert view(tables, SETTINGS).changed == []


def test_saved_values_override_the_defaults(tables):
    save(tables, changed(search_boundary_text=NEW_BOUNDARY, grounding_threshold=0.5))

    effective = effective_settings(tables, SETTINGS)

    assert effective.search_boundary_text == NEW_BOUNDARY
    assert effective.grounding_threshold == 0.5
    assert effective.proprietary_text == SETTINGS.proprietary_text
    assert view(tables, SETTINGS).changed == [
        "search_boundary_text",
        "grounding_threshold",
    ]


def test_saving_twice_keeps_one_row_per_setting(tables):
    save(tables, changed(search_boundary_text="first"))
    save(tables, changed(search_boundary_text="second"))

    assert current_values(tables, SETTINGS).search_boundary_text == "second"
    assert tables.execute("SELECT count(*) FROM app_settings").fetchone()[0] == 6


def test_reset_restores_the_defaults(tables):
    save(tables, changed(search_boundary_text=NEW_BOUNDARY))

    reset(tables)

    assert current_values(tables, SETTINGS) == defaults_of(SETTINGS)


def test_effective_settings_never_change_anything_else(tables):
    save(tables, changed(search_boundary_text=NEW_BOUNDARY))

    effective = effective_settings(tables, SETTINGS)

    assert effective.model_dump(
        exclude={"search_boundary_text"}
    ) == SETTINGS.model_dump(exclude={"search_boundary_text"})


def test_a_broken_saved_value_is_ignored(tables):
    tables.execute(
        "INSERT INTO app_settings (name, value) VALUES ('grounding_threshold', 'high')"
    )

    assert current_values(tables, SETTINGS) == defaults_of(SETTINGS)


def test_unknown_saved_names_are_ignored(tables):
    tables.execute(
        "INSERT INTO app_settings (name, value) VALUES ('answer_model', 'other-model')"
    )

    assert effective_settings(tables, SETTINGS).answer_model == SETTINGS.answer_model


@pytest.mark.parametrize(
    "bad",
    [
        {"search_boundary_text": ""},
        {"proprietary_text": "   "},
        {"fallback_disclaimer": "x" * 501},
        {"grounding_threshold": 1.5},
        {"grounding_threshold": -0.1},
    ],
)
def test_invalid_values_are_rejected(bad):
    with pytest.raises(ValidationError):
        LiveSettings(**{**defaults_of(SETTINGS).model_dump(), **bad})


def test_texts_are_trimmed():
    values = LiveSettings(
        **{**defaults_of(SETTINGS).model_dump(), "mixed_note_text": "  Note.  "}
    )

    assert values.mixed_note_text == "Note."


# --- through the API and the pipeline ---


@pytest.fixture
def api(world):
    engine = make_engine(
        world,
        ScriptedClassifier(classified("off_topic")),
        admin_settings_enabled=True,
    )
    client = TestClient(create_app(engine.settings, all_up, engine))
    try:
        yield client, engine
    finally:
        client.post("/api/settings/reset")


@pytest.fixture
def locked_api(world):
    """The API as it starts by default: the admin settings are switched off."""
    engine = make_engine(world, ScriptedClassifier(classified("off_topic")))
    return TestClient(create_app(engine.settings, all_up, engine))


# --- the admin switch ---


def test_admin_settings_are_switched_off_by_default():
    assert SETTINGS.admin_settings_enabled is False


def test_locked_api_refuses_to_show_the_internal_settings(locked_api):
    response = locked_api.get("/api/settings")

    assert response.status_code == 403
    body = response.json()
    assert body["success"] is False
    assert body["data"] is None
    assert "switched off" in body["error"]


def test_locked_api_refuses_to_save_and_nothing_changes(locked_api, world):
    values = {
        **defaults_of(SETTINGS).model_dump(),
        "search_boundary_text": "Changed by a sales user.",
        "grounding_threshold": 0.0,
    }

    saved = locked_api.put("/api/settings", json=values)
    reset = locked_api.post("/api/settings/reset")

    assert (saved.status_code, reset.status_code) == (403, 403)
    assert world.db.execute("SELECT count(*) FROM app_settings").fetchone()[0] == 0


def test_locked_api_still_answers_searches(locked_api, world):
    user_id = world.db.execute(
        "SELECT id FROM users WHERE username = 'aaron-veldra'"
    ).fetchone()[0]

    response = locked_api.post(
        "/api/search", json={"query": "t3ll me a j0ke"}, headers={"X-User-Id": user_id}
    )

    assert response.status_code == 200
    assert "specialized search engine" in response.text


def body_with(client: TestClient, **values) -> dict:
    current = client.get("/api/settings").json()["data"]["values"]
    return {**current, **values}


def test_settings_page_data(api):
    client, engine = api

    data = client.get("/api/settings").json()["data"]

    assert data["values"] == data["defaults"]
    assert data["values"]["search_boundary_text"].startswith("I am a specialized")
    assert data["answer_model"] == engine.settings.answer_model
    assert "openai_api_key" not in str(data).lower()


def test_changed_boundary_text_is_used_by_the_next_question_without_a_restart(
    api, world
):
    client, _ = api
    saved = client.put(
        "/api/settings", json=body_with(client, search_boundary_text=NEW_BOUNDARY)
    )

    events = parse_sse(
        client.post(
            "/api/search",
            json={"query": "Tell me a joke"},
            headers=as_user(world, "aaron-veldra"),
        ).text
    )

    text = "".join(event["text"] for event in events if event["type"] == "token")
    assert saved.status_code == 200
    assert saved.json()["data"]["changed"] == ["search_boundary_text"]
    assert text == NEW_BOUNDARY


def test_reset_brings_the_original_text_back(api, world):
    client, engine = api
    client.put(
        "/api/settings", json=body_with(client, search_boundary_text=NEW_BOUNDARY)
    )

    client.post("/api/settings/reset")
    events = list(
        answer_events(engine, scope_of(world, "aaron-veldra"), "Tell me a joke")
    )

    text = "".join(event.text for event in events if event.type == "token")
    assert text == engine.settings.search_boundary_text


@pytest.mark.parametrize(
    ("bad", "field"),
    [
        ({"search_boundary_text": ""}, "search_boundary_text"),
        ({"grounding_threshold": 2}, "grounding_threshold"),
    ],
)
def test_invalid_values_are_not_saved_and_the_field_is_named(api, bad, field):
    client, _ = api

    response = client.put("/api/settings", json=body_with(client, **bad))

    assert response.status_code == 422
    assert field in response.json()["error"]
    assert client.get("/api/settings").json()["data"]["changed"] == []


def test_raised_score_limit_turns_an_answer_into_a_refusal(world):
    engine = make_engine(
        world, ScriptedClassifier(classified()), admin_settings_enabled=True
    )
    client = TestClient(create_app(engine.settings, all_up, engine))
    question = {"query": "What is the eradication rate for Streptococcus pneumoniae?"}
    headers = as_user(world, "aaron-veldra")
    try:
        before = parse_sse(
            client.post("/api/search", json=question, headers=headers).text
        )
        client.put("/api/settings", json=body_with(client, grounding_threshold=0.99))
        after = parse_sse(
            client.post("/api/search", json=question, headers=headers).text
        )
    finally:
        client.post("/api/settings/reset")

    assert before[-1]["tier"] == "grounded"
    assert after[-1]["tier"] == "proprietary_guardrail"
