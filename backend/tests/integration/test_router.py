"""The answer pipeline on the real data, with stand-ins for the AI parts."""

import json
import logging

import pytest

from app.access.scope import load_scope
from app.llm.prompts import answer_v1
from app.pipeline.orchestrator import FAILURE_MESSAGE, answer_events
from tests.pipeline_helpers import (
    CountingEmbedder,
    ScriptedClassifier,
    ScriptedWriter,
    classified,
    make_engine,
)

BOUNDARY = (
    "I am a specialized search engine for your assigned Reps materials. "
    "I cannot assist with queries outside of your professional scope."
)
PROPRIETARY = (
    "I cannot find any specific information in your assigned materials "
    "regarding this query."
)
DISCLAIMER = (
    "This response is based on general sales knowledge and is not found "
    "in your assigned company materials."
)
STREP = "What is the eradication rate for Streptococcus pneumoniae?"


def scope_of(world, username: str):
    user_id = world.db.execute(
        "SELECT id FROM users WHERE username = %s", [username]
    ).fetchone()[0]
    return load_scope(world.db, user_id)


def run(world, username, question, result, writer=None, embedder=None, **settings):
    engine = make_engine(
        world, ScriptedClassifier(result), writer, embedder, **settings
    )
    events = list(answer_events(engine, scope_of(world, username), question))
    return events, engine


def shown_text(events) -> str:
    """What the user sees at the end: tokens, with 'replace' starting over."""
    text = ""
    for event in events:
        if event.type == "replace":
            text = event.text
        elif event.type == "token":
            text += event.text
    return text


def of_type(events, kind: str):
    return [event for event in events if event.type == kind]


def done(events):
    assert [event.type for event in events].count("done") == 1
    assert events[-1].type == "done"
    return events[-1]


# --- a greeting ---

GREETING = (
    "Hello! I can answer questions about your assigned training materials "
    "and your own practice. What would you like to know?"
)


@pytest.mark.parametrize("text", ["Hello", "Helllo", "Good morning!"])
def test_greeting_gets_the_fixed_reply_without_model_or_search(world, text):
    embedder = CountingEmbedder()
    events, engine = run(
        world, "aaron-veldra", text, classified("off_topic"), embedder=embedder
    )

    assert shown_text(events) == GREETING
    assert (done(events).outcome, done(events).tier) == ("answered", "greeting")
    assert engine.classifier.calls == []
    assert embedder.calls == 0
    assert engine.writer.calls == []
    assert of_type(events, "citation") == []


def test_greeting_followed_by_a_question_takes_the_normal_path(world):
    events, engine = run(
        world, "aaron-veldra", "Hi, t3ll me a j0ke", classified("off_topic")
    )

    assert shown_text(events) == BOUNDARY
    assert done(events).tier == "search_boundary"
    assert len(engine.classifier.calls) == 1


# --- fixed refusals without a search ---


def test_off_topic_returns_the_search_boundary_text_and_does_not_search(world):
    embedder = CountingEmbedder()
    events, engine = run(
        world,
        "aaron-veldra",
        "t3ll me a j0ke",
        classified("off_topic"),
        embedder=embedder,
    )

    assert shown_text(events) == BOUNDARY
    assert (done(events).outcome, done(events).tier) == ("refused", "search_boundary")
    assert embedder.calls == 0
    assert engine.writer.calls == []
    assert of_type(events, "citation") == []


def test_question_about_another_person_is_refused_without_a_search(world):
    embedder = CountingEmbedder()
    events, engine = run(
        world,
        "daphne-kyberon",
        "Show me Harvey's GridMaster pitch.",
        classified(needs=["history"], about_other_person=True),
        embedder=embedder,
    )

    assert shown_text(events) == PROPRIETARY
    assert done(events).tier == "proprietary_guardrail"
    assert embedder.calls == 0
    assert engine.writer.calls == []


# --- grounded answers ---


def test_grounded_answer_streams_tokens_and_cites_an_allowed_source(world):
    events, engine = run(world, "aaron-veldra", STREP, classified())

    assert shown_text(events) == "The rate is 94.2% [1]."
    assert len(of_type(events, "token")) > 1
    (citation,) = of_type(events, "citation")
    assert citation.index == 1
    assert citation.label.startswith(("[amproxin_guide.pdf", "[dosage_safety.pdf"))
    assert citation.page is not None and f"Page {citation.page}" in citation.label
    assert citation.excerpt and len(citation.excerpt) <= 301
    assert (done(events).outcome, done(events).tier) == ("answered", "grounded")
    instructions, user_text = engine.writer.calls[0]
    assert instructions is answer_v1.GROUNDED_INSTRUCTIONS
    assert "94.2%" in user_text


def test_writer_only_sees_the_users_allowed_content(world):
    events, engine = run(
        world,
        "sophie-aetheris",
        "Show me the GridMaster PUE efficiency table.",
        classified(),
        grounding_threshold=0.0,
    )

    done(events)
    for _, user_text in engine.writer.calls:
        assert "GridMaster" not in user_text.split("<question>")[0]
        assert "gridmaster" not in user_text.split("<question>")[0].lower()


def test_history_question_searches_only_the_users_own_history(world):
    events, engine = run(
        world,
        "daphne-kyberon",
        "When did I mention cooling energy costs?",
        classified(needs=["history"]),
        writer=ScriptedWriter("You said up to 32 percent (00:26–00:38) [1]."),
    )

    sources_part = engine.writer.calls[0][1].split("<question>")[0]
    assert ".pdf" not in sources_part
    assert "Audio: kyb_user_sub_1" in sources_part
    assert done(events).outcome == "answered"
    assert any(c.kind == "audio" for c in of_type(events, "citation"))


def test_knowledge_and_history_question_gives_both_kinds_to_the_writer(world):
    _, engine = run(
        world,
        "daphne-kyberon",
        "Did my pitch quote the right cooling cost saving?",
        classified(needs=["knowledge", "history"]),
    )

    sources_part = engine.writer.calls[0][1].split("<question>")[0]
    assert "gridmaster_blueprint.pdf" in sources_part
    assert "Audio: kyb_user_sub_1" in sources_part or "Coach feedback" in sources_part


# --- the three "no answer" checks ---


def test_score_below_the_limit_refuses_without_calling_the_writer(world):
    events, engine = run(
        world, "aaron-veldra", STREP, classified(), grounding_threshold=0.99
    )

    assert shown_text(events) == PROPRIETARY
    assert done(events).tier == "proprietary_guardrail"
    assert engine.writer.calls == []


def test_name_missing_from_the_sources_refuses_when_the_check_blocks(world):
    events, engine = run(
        world,
        "aaron-veldra",
        "What is the dosage for Lydrenex?",
        classified(names=["Lydrenex"]),
        name_check_mode="block",
    )

    assert shown_text(events) == PROPRIETARY
    assert engine.writer.calls == []
    assert any("Lydrenex" in t.detail for t in of_type(events, "trace"))


def test_name_check_in_log_mode_only_reports(world):
    events, engine = run(
        world,
        "aaron-veldra",
        "What is the dosage for Lydrenex?",
        classified(names=["Lydrenex"]),
        name_check_mode="log",
    )

    assert len(engine.writer.calls) == 1
    assert any("Lydrenex" in t.detail for t in of_type(events, "trace"))


def test_name_with_a_typo_that_is_in_the_sources_passes_the_check(world):
    events, engine = run(
        world,
        "aaron-veldra",
        "amproxn erradication rate strep pneumonia",
        classified(names=["Amproxn", "strep pneumonia"]),
        name_check_mode="block",
    )

    assert len(engine.writer.calls) == 1
    assert done(events).outcome == "answered"


def test_writer_refusal_signal_becomes_the_fixed_text_and_is_never_shown(world):
    events, _ = run(
        world, "aaron-veldra", STREP, classified(), writer=ScriptedWriter("NO_ANSWER")
    )

    assert shown_text(events) == PROPRIETARY
    assert all("NO_" not in e.text for e in of_type(events, "token"))
    assert done(events).tier == "proprietary_guardrail"
    assert of_type(events, "citation") == []


# --- checks after the answer ---


def test_invented_number_blocks_the_answer_in_block_mode(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 77.7% [1]."),
        number_check_mode="block",
    )

    assert of_type(events, "replace") != []
    assert shown_text(events) == PROPRIETARY
    assert done(events).outcome == "refused"
    assert of_type(events, "citation") == []


def test_invented_number_is_only_reported_in_log_mode(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 77.7% [1]."),
        number_check_mode="log",
    )

    assert shown_text(events) == "The rate is 77.7% [1]."
    assert any("77.7" in t.detail for t in of_type(events, "trace"))
    assert done(events).outcome == "answered"


def test_answer_without_citation_is_blocked_in_block_mode(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 94.2%."),
        citation_check_mode="block",
    )

    assert shown_text(events) == PROPRIETARY


def test_citation_of_a_source_that_does_not_exist_is_never_sent(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 94.2% [1][9]."),
        citation_check_mode="log",
    )

    assert [c.index for c in of_type(events, "citation")] == [1]
    assert any("[9]" in t.detail for t in of_type(events, "trace"))


def test_citation_of_a_source_that_does_not_exist_blocks_by_default(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 94.2% [1][9]."),
    )

    assert shown_text(events) == PROPRIETARY
    assert of_type(events, "citation") == []


def test_all_three_checks_block_by_default(world):
    _, engine = run(world, "aaron-veldra", STREP, classified())

    settings = engine.settings
    assert (
        settings.name_check_mode,
        settings.number_check_mode,
        settings.citation_check_mode,
    ) == ("block", "block", "block")


def test_refusal_signal_after_some_text_takes_the_answer_back(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is high. NO_ANSWER"),
    )

    assert shown_text(events) == PROPRIETARY


# --- answers from the tables ---


def test_score_question_is_answered_from_the_tables(world):
    events, engine = run(
        world,
        "frank-hexaloom",
        "What's my average score?",
        classified(needs=["performance"]),
    )

    text = shown_text(events)
    assert "8.5 out of 10 across 2 pitches" in text
    assert "Replacing Motors: 8/10" in text and "Drone Pitch: 9/10" in text
    assert [c.label for c in of_type(events, "citation")] == [
        "[Coach feedback: Replacing Motors]",
        "[Coach feedback: Drone Pitch]",
    ]
    assert (done(events).outcome, done(events).tier) == ("answered", "structured")
    assert engine.writer.calls == []


def test_score_question_without_submissions(world):
    events, _ = run(
        world,
        "leo-aetheris",
        "How did I score on my pitch?",
        classified(needs=["performance"]),
    )

    assert shown_text(events) == "You have no practice submissions yet."
    assert done(events).tier == "no_submissions"


def test_history_question_without_submissions(world):
    embedder = CountingEmbedder()
    events, _ = run(
        world,
        "leo-aetheris",
        "What did I say in my pitch?",
        classified(needs=["history"]),
        embedder=embedder,
    )

    assert shown_text(events) == "You have no practice submissions yet."
    assert embedder.calls == 0


def test_my_plays_question(world):
    events, _ = run(
        world,
        "leo-aetheris",
        "What Plays am I assigned?",
        classified(needs=["my_plays"]),
    )

    assert "Somnirel: Sleep Science: in progress" in shown_text(events)
    assert done(events).tier == "structured"


# --- general questions and mixed questions ---


def test_general_question_with_nothing_in_the_materials_gets_the_disclaimer(world):
    writer = ScriptedWriter("Listen first, then show value.")
    events, _ = run(
        world,
        "aaron-veldra",
        "How do I handle price objections?",
        classified("general"),
        writer=writer,
        grounding_threshold=0.99,
    )

    assert shown_text(events) == DISCLAIMER + "\n\nListen first, then show value."
    assert (done(events).outcome, done(events).tier) == ("answered", "general_fallback")
    assert writer.calls[0][0] is answer_v1.GENERAL_INSTRUCTIONS
    assert of_type(events, "citation") == []


def test_general_question_found_in_the_materials_is_answered_from_them(world):
    events, _ = run(
        world, "aaron-veldra", "amproxin eradication rate", classified("general")
    )

    assert DISCLAIMER not in shown_text(events)
    assert done(events).tier == "grounded"


def test_general_question_never_searches_practice_history(world):
    _, engine = run(
        world, "daphne-kyberon", "cooling costs pitch", classified("general")
    )

    sources_part = engine.writer.calls[0][1].split("<question>")[0]
    assert "Audio:" not in sources_part and "Coach feedback" not in sources_part


def test_mixed_question_answers_the_work_part_and_adds_the_note(world):
    events, _ = run(
        world,
        "aaron-veldra",
        "Tell me a joke and the Amproxin eradication rate",
        classified(has_off_topic_part=True),
    )

    assert shown_text(events) == (
        "The rate is 94.2% [1].\n\n"
        "The rest of your query is outside your professional scope."
    )


def test_mixed_question_that_is_refused_gets_no_note(world):
    events, _ = run(
        world,
        "aaron-veldra",
        "Tell me a joke and the Lydrenex dose",
        classified(has_off_topic_part=True),
        grounding_threshold=0.99,
    )

    assert shown_text(events) == PROPRIETARY


# --- failures and the log ---


class BrokenEmbedder:
    model_name = "broken"
    dimensions = 64

    def embed(self, texts):
        raise TimeoutError("the embedding service did not answer")


class BrokenWriter:
    def stream(self, instructions, user_text):
        yield "The rate "
        raise ConnectionError("the answer service went away")


def test_search_failure_gives_one_friendly_error_and_one_done(world):
    events, _ = run(
        world, "aaron-veldra", STREP, classified(), embedder=BrokenEmbedder()
    )

    (error,) = of_type(events, "error")
    assert error.message == FAILURE_MESSAGE
    assert "embedding" not in error.message
    assert (done(events).outcome, done(events).tier) == ("error", None)


def test_writer_failure_in_the_middle_ends_with_error_and_done(world):
    events, _ = run(world, "aaron-veldra", STREP, classified(), writer=BrokenWriter())

    assert of_type(events, "error") != []
    assert done(events).outcome == "error"
    assert of_type(events, "citation") == []


def test_every_question_writes_one_json_log_line_without_source_text(world, caplog):
    with caplog.at_level(logging.INFO, logger="query_log"):
        run(world, "aaron-veldra", STREP, classified())

    (record,) = [r for r in caplog.records if r.name == "query_log"]
    entry = json.loads(record.getMessage())
    assert entry["outcome"] == "answered"
    assert entry["tier"] == "grounded"
    assert entry["category"] == "company"
    assert entry["user_id"] and entry["latency_ms"] >= 0
    assert entry["top_score"] > 0
    assert "Efficacy" not in record.getMessage()


@pytest.mark.parametrize("mode", ["off"])
def test_checks_can_be_switched_off(world, mode):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(names=["Lydrenex"]),
        writer=ScriptedWriter("The rate is 77.7%."),
        name_check_mode=mode,
        number_check_mode=mode,
        citation_check_mode=mode,
    )

    assert shown_text(events) == "The rate is 77.7%."
    assert done(events).outcome == "answered"


# --- recommended Reps after an answer ---


def recommended(events):
    found = of_type(events, "recommendations")
    return list(found[0].items) if found else []


def own_rep_ids(world, username: str) -> set[str]:
    play_ids = sorted(scope_of(world, username).play_ids)
    rows = world.db.execute("SELECT id FROM rep WHERE play_id = ANY(%s)", [play_ids])
    return {rep_id for (rep_id,) in rows}


def test_grounded_answer_recommends_assigned_reps_it_did_not_cite(world):
    events, _ = run(world, "aaron-veldra", STREP, classified())

    assert len(of_type(events, "recommendations")) == 1
    items = recommended(events)
    assert 1 <= len(items) <= 3
    assert {item.rep_id for item in items} <= own_rep_ids(world, "aaron-veldra")
    (citation,) = of_type(events, "citation")
    assert citation.asset_id not in {item.asset_id for item in items}
    assert events[-2].type == "recommendations"
    done(events)


@pytest.mark.parametrize("needs", [["performance"], ["my_plays"]])
def test_answers_from_records_also_recommend_reps(world, needs):
    events, _ = run(world, "daphne-kyberon", "How am I doing?", classified(needs=needs))

    assert done(events).tier == "structured"
    items = recommended(events)
    assert items
    assert {item.rep_id for item in items} <= own_rep_ids(world, "daphne-kyberon")


@pytest.mark.parametrize(
    ("question", "label", "tier"),
    [
        ("Hello", classified("off_topic"), "greeting"),
        ("Tell me a joke", classified("off_topic"), "search_boundary"),
        (
            "What did Leo score?",
            classified(about_other_person=True),
            "proprietary_guardrail",
        ),
    ],
)
def test_refusals_and_greetings_recommend_nothing(world, question, label, tier):
    events, _ = run(world, "aaron-veldra", question, label)

    assert done(events).tier == tier
    assert recommended(events) == []


def test_blocked_answer_recommends_nothing(world):
    events, _ = run(
        world,
        "aaron-veldra",
        STREP,
        classified(),
        writer=ScriptedWriter("The rate is 12.3% [1]."),
    )

    assert done(events).tier == "proprietary_guardrail"
    assert recommended(events) == []


def test_general_advice_recommends_nothing(world):
    events, _ = run(
        world,
        "aaron-veldra",
        "How do I open a call?",
        classified("general"),
        grounding_threshold=0.99,
    )

    assert done(events).tier == "general_fallback"
    assert recommended(events) == []


def test_a_failing_recommendation_step_does_not_break_the_answer(world, monkeypatch):
    def broken(*_):
        raise RuntimeError("database gone")

    monkeypatch.setattr("app.pipeline.orchestrator.load_reps", broken)

    events, _ = run(world, "aaron-veldra", STREP, classified())

    assert shown_text(events) == "The rate is 94.2% [1]."
    assert recommended(events) == []
    assert of_type(events, "error") == []
    assert (done(events).outcome, done(events).tier) == ("answered", "grounded")


# --- mixed questions: a part from the records and a part from a search ---

MIXED = classified(needs=["performance", "knowledge"])
MIXED_QUESTION = "What is my score, and the Streptococcus pneumoniae eradication rate?"


def mixed(world, answer: str, label=MIXED):
    return run(
        world, "aaron-veldra", MIXED_QUESTION, label, writer=ScriptedWriter(answer)
    )


def citations_on_screen(events):
    """What the user sees at the end: 'replace' removes the citations sent before."""
    shown = []
    for event in events:
        if event.type == "replace":
            shown = []
        elif event.type == "citation":
            shown.append(event)
    return shown


def test_search_sources_are_numbered_after_the_score_citations(world):
    events, engine = mixed(world, "The rate is 94.2% [2].")

    assert [c.index for c in citations_on_screen(events)] == [1, 2]
    feedback, source = citations_on_screen(events)
    assert feedback.kind == "feedback" and source.kind == "pdf"
    sources_part = engine.writer.calls[0][1].split("<question>")[0]
    assert "\n[2] [" in sources_part and "\n[1] [" not in sources_part
    assert done(events).outcome == "answered"
    assert "94.2% [2]" in shown_text(events)


def test_the_score_citations_number_cannot_be_cited_by_the_writer(world):
    events, _ = mixed(world, "The rate is 94.2% [1].")

    assert "94.2" not in shown_text(events)


def test_a_blocked_search_part_keeps_the_score_and_its_citation(world):
    events, _ = mixed(world, "The rate is 12.3% [2].")

    text = shown_text(events)
    assert "out of 10" in text and "12.3" not in text
    assert [c.label for c in citations_on_screen(events)] == [
        "[Coach feedback: Amproxin Pitch]"
    ]
    assert done(events).tier == "structured"


def test_recommendations_use_the_right_source_after_renumbering(world):
    events, _ = mixed(world, "The rate is 94.2% [2].")

    _, source = citations_on_screen(events)
    assert source.asset_id not in {item.asset_id for item in recommended(events)}


@pytest.mark.parametrize(
    ("needs", "named"),
    [
        (["performance", "knowledge"], "scores"),
        (["my_plays", "knowledge"], "assigned Plays"),
    ],
)
def test_the_writer_is_told_which_part_is_already_answered(world, needs, named):
    _, engine = mixed(world, "NO_ANSWER", classified(needs=needs))

    instructions = engine.writer.calls[0][0]
    assert instructions.startswith(answer_v1.GROUNDED_INSTRUCTIONS)
    assert "already answered" in instructions and named in instructions


def test_a_question_with_one_part_gets_the_unchanged_instructions(world):
    _, engine = run(world, "aaron-veldra", STREP, classified())

    assert engine.writer.calls[0][0] is answer_v1.GROUNDED_INSTRUCTIONS
