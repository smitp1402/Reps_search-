"""The MCP tools on the real data, called the way an AI application calls them."""

import asyncio
import json

import pytest
from mcp import Client

from app.api.rate_limit import RateLimiter
from app.mcp_server.server import build_server
from app.mcp_server.tools import (
    NOTE_FOUND,
    NOTE_NOTHING,
    RATE_LIMITED,
    UNKNOWN_USER,
    RepsTools,
)
from tests.pipeline_helpers import (
    CountingEmbedder,
    ScriptedClassifier,
    ScriptedWriter,
    classified,
    make_engine,
)

STREP = "What is the eradication rate for Streptococcus pneumoniae?"


def server_for(world, username: str, limit: int = 100, embedder=None, **settings):
    engine = make_engine(
        world, ScriptedClassifier(classified()), embedder=embedder, **settings
    )
    return build_server(RepsTools(engine, username, RateLimiter(limit)))


def call(server, name: str, arguments: dict | None = None):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(name, arguments or {})

    return asyncio.run(run())


def listed(server):
    async def run():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return asyncio.run(run())


def data_of(result) -> dict:
    assert result.is_error is False, result.content[0].text
    return result.structured_content


def error_of(result) -> str:
    assert result.is_error is True
    return result.content[0].text


def test_the_four_tools_are_listed_with_input_and_output_shapes(world):
    tools = {tool.name: tool for tool in listed(server_for(world, "aaron-veldra"))}

    assert set(tools) == {"search_plays", "search_feedback", "get_scores", "ask_reps"}
    assert list(tools["ask_reps"].input_schema["properties"]) == ["question"]
    assert list(tools["search_plays"].input_schema["properties"]) == ["query"]
    assert list(tools["search_feedback"].input_schema["properties"]) == ["query"]
    assert tools["get_scores"].input_schema.get("properties", {}) == {}
    for tool in tools.values():
        assert tool.output_schema, tool.name
        assert tool.description, tool.name


def test_search_plays_returns_cited_passages_from_the_users_plays(world):
    server = server_for(world, "aaron-veldra")

    data = data_of(call(server, "search_plays", {"query": STREP}))

    assert set(data) == {"results", "note"}
    assert data["note"] == NOTE_FOUND
    assert 1 <= len(data["results"]) <= 5
    for passage in data["results"]:
        assert set(passage) == {"citation", "text"}
        assert passage["citation"].startswith("[")
        assert "coach feedback" not in passage["citation"].lower()
    assert any("94.2%" in passage["text"] for passage in data["results"])


def test_search_feedback_returns_only_the_users_own_history(world):
    server = server_for(world, "daphne-kyberon", grounding_threshold=0.0)

    data = data_of(call(server, "search_feedback", {"query": "cooling energy costs"}))

    assert data["results"]
    for passage in data["results"]:
        assert ".pdf" not in passage["citation"]


def test_the_answer_text_matches_the_structured_data(world):
    result = call(server_for(world, "aaron-veldra"), "search_plays", {"query": STREP})

    assert json.loads(result.content[0].text) == result.structured_content


def test_get_scores_reads_the_users_own_scores(world):
    rows = world.db.execute(
        "SELECT f.score FROM feedback f JOIN submission s ON s.id = f.submission_id"
        " JOIN users u ON u.id = s.user_id WHERE u.username = 'aaron-veldra'"
    ).fetchall()

    data = data_of(call(server_for(world, "aaron-veldra"), "get_scores"))

    assert data["count"] == len(rows) > 0
    assert data["average"] == round(sum(score for (score,) in rows) / len(rows), 2)
    for row in data["scores"]:
        assert set(row) == {"rep_title", "score", "submitted_on"}


def test_get_scores_without_practice_is_empty(world):
    (username,) = world.db.execute(
        "SELECT username FROM users u WHERE is_active AND NOT EXISTS"
        " (SELECT 1 FROM submission s WHERE s.user_id = u.id) ORDER BY username LIMIT 1"
    ).fetchone()

    data = data_of(call(server_for(world, username), "get_scores"))

    assert data == {"count": 0, "average": None, "scores": []}


def test_nothing_good_enough_says_so(world):
    server = server_for(world, "aaron-veldra", grounding_threshold=1.0)

    data = data_of(call(server, "search_plays", {"query": STREP}))

    assert data == {"results": [], "note": NOTE_NOTHING}


@pytest.mark.parametrize("query", ["", "   ", "x" * 501])
def test_bad_query_is_an_error_and_nothing_is_searched(world, query):
    embedder = CountingEmbedder()
    server = server_for(world, "aaron-veldra", embedder=embedder)

    message = error_of(call(server, "search_plays", {"query": query}))

    assert "query" in message.lower()
    assert embedder.calls == 0


@pytest.mark.parametrize("tool", ["search_plays", "search_feedback", "get_scores"])
def test_unknown_or_inactive_user_gets_nothing(world, tool):
    (inactive,) = world.db.execute(
        "SELECT username FROM users WHERE NOT is_active ORDER BY username LIMIT 1"
    ).fetchone()
    arguments = {} if tool == "get_scores" else {"query": STREP}

    for username in ("nobody-here", inactive):
        embedder = CountingEmbedder()
        server = server_for(world, username, embedder=embedder)

        assert UNKNOWN_USER in error_of(call(server, tool, arguments))
        assert embedder.calls == 0


def test_too_many_calls_are_refused(world):
    server = server_for(world, "aaron-veldra", limit=2)

    data_of(call(server, "get_scores"))
    data_of(call(server, "get_scores"))

    assert RATE_LIMITED in error_of(call(server, "get_scores"))


def test_an_unexpected_failure_shows_no_internal_detail(world):
    class Broken(CountingEmbedder):
        def embed(self, texts):
            raise RuntimeError("secret internal address 10.0.0.7")

    server = server_for(world, "aaron-veldra", embedder=Broken())

    message = error_of(call(server, "search_plays", {"query": STREP}))

    assert "10.0.0.7" not in message and "secret" not in message


# --- ask_reps: the whole answer pipeline, with all its checks ---

REFUSAL = (
    "I cannot find any specific information in your assigned materials "
    "regarding this query."
)


def asking(world, username="aaron-veldra", label=None, writer=None, limit=100, **extra):
    engine = make_engine(
        world, ScriptedClassifier(label or classified()), writer, **extra
    )
    return build_server(RepsTools(engine, username, RateLimiter(limit))), engine


def ask(server, question=STREP):
    return call(server, "ask_reps", {"question": question})


def test_ask_reps_returns_the_checked_answer_with_matching_citations(world):
    server, _ = asking(world)

    data = data_of(ask(server))

    assert set(data) == {"outcome", "tier", "answer", "citations"}
    assert (data["outcome"], data["tier"]) == ("answered", "grounded")
    assert data["answer"] == "The rate is 94.2% [1]."
    (citation,) = data["citations"]
    assert citation["number"] == 1
    assert citation["citation"].startswith("[")


def test_a_replaced_answer_never_leaves_the_server(world):
    server, _ = asking(world, writer=ScriptedWriter("The rate is 12.3% [1]."))

    result = ask(server)
    data = data_of(result)

    assert data == {
        "outcome": "refused",
        "tier": "proprietary_guardrail",
        "answer": REFUSAL,
        "citations": [],
    }
    assert "12.3" not in result.content[0].text


def test_the_writers_refusal_signal_is_never_returned(world):
    server, _ = asking(world, writer=ScriptedWriter("NO_ANSWER"))

    result = ask(server)

    assert data_of(result)["answer"] == REFUSAL
    assert "NO_ANSWER" not in result.content[0].text


def test_ask_reps_keeps_the_search_boundary(world):
    server, engine = asking(world, label=classified("off_topic"))

    data = data_of(ask(server, "Tell me a joke"))

    assert (data["outcome"], data["tier"]) == ("refused", "search_boundary")
    assert data["answer"].startswith("I am a specialized search engine")
    assert engine.writer.calls == []


def test_ask_reps_answers_score_questions_from_the_database(world):
    server, _ = asking(world, label=classified(needs=["performance"]))

    data = data_of(ask(server, "What is my average score?"))

    assert data["tier"] == "structured"
    assert "average score is 6" in data["answer"]


def test_ask_reps_reads_only_the_configured_users_content(world):
    server, engine = asking(world, "sophie-aetheris", grounding_threshold=0.0)

    data_of(ask(server, "Show me the GridMaster PUE efficiency table."))

    for _, user_text in engine.writer.calls:
        assert "gridmaster" not in user_text.split("<question>")[0].lower()


def test_a_pipeline_failure_is_an_error_without_detail_or_partial_text(world):
    class Broken(ScriptedWriter):
        def stream(self, instructions, user_text):
            yield "Half an answ"
            raise RuntimeError("secret internal address 10.0.0.7")

    server, _ = asking(world, writer=Broken())

    message = error_of(ask(server))

    assert "Half" not in message and "10.0.0.7" not in message
    assert "could not be completed" in message


@pytest.mark.parametrize("question", ["", "x" * 501])
def test_ask_reps_checks_the_question_before_any_model_call(world, question):
    server, engine = asking(world)

    error_of(ask(server, question))

    assert engine.classifier.calls == []


def test_ask_reps_refuses_an_unknown_user_and_counts_toward_the_call_limit(world):
    stranger, engine = asking(world, "nobody-here")
    assert UNKNOWN_USER in error_of(ask(stranger))
    assert engine.classifier.calls == []

    server, _ = asking(world, limit=1)
    data_of(call(server, "get_scores"))
    assert RATE_LIMITED in error_of(ask(server))


def test_questions_from_this_door_are_marked_in_the_query_log(world, caplog):
    server, _ = asking(world)

    with caplog.at_level("INFO", logger="query_log"):
        data_of(ask(server))

    records = [json.loads(r.message) for r in caplog.records if r.name == "query_log"]
    assert [record["door"] for record in records] == ["mcp"]
