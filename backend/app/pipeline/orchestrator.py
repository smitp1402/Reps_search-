"""The answer pipeline: classify the question, then follow one fixed path.

    off-topic            -> Search Boundary text, no search
    about another person -> Proprietary text, no search
    scores / my Plays    -> fixed database queries, text built by code
    knowledge / history  -> scoped search -> checks -> grounded answer with citations
    general              -> search first; if nothing fits, general advice + disclaimer

An answer from the user's own content ends with a few recommended Reps.

The AI never decides what the user may see, and never writes a guardrail text.
"""

import logging
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

import psycopg
from qdrant_client import QdrantClient

from app.access.scope import SOURCE_HISTORY, SOURCE_KNOWLEDGE, Scope
from app.core.config import Settings
from app.core.schemas import (
    CitationEvent,
    DoneEvent,
    ErrorEvent,
    RecommendationsEvent,
    RecommendedRep,
    ReplaceEvent,
    StreamEvent,
    TokenEvent,
    TraceEvent,
)
from app.core.tracing import record_trace_result, trace_events
from app.db.live_settings import effective_settings
from app.db.user_data import UserProfile, load_asset_info, load_profile, load_reps
from app.llm.prompts import answer_v1, classifier_v1
from app.llm.transcriber import Transcriber
from app.pipeline import structured
from app.pipeline.answer import SentinelGuard, Writer, sources_block, texts_of
from app.pipeline.checks import (
    cited_indices,
    invalid_citations,
    missing_names,
    unsupported_numbers,
)
from app.pipeline.citations import AssetInfo, Citation, citation_of
from app.pipeline.classifier import Classifier, ClassifierResult
from app.pipeline.greeting import is_greeting
from app.pipeline.query_log import write_query_log
from app.pipeline.recommend import Recommendation, recommend
from app.pipeline.retriever import Source, search
from loader.embed import Embedder

logger = logging.getLogger(__name__)

FAILURE_MESSAGE = "The search could not be completed. Please try again in a moment."
PARAGRAPH = "\n\n"


class Connect(Protocol):
    """Opens a database connection, on behalf of one user when an ID is given."""

    def __call__(self, user_id: str | None = None) -> psycopg.Connection: ...


@dataclass(frozen=True, slots=True)
class Engine:
    """Everything the pipeline needs. Tests pass in fakes."""

    settings: Settings
    connect: Connect
    qdrant: QdrantClient
    embedder: Embedder
    classifier: Classifier
    writer: Writer
    transcriber: Transcriber | None = None  # speech to text; None = voice input off


@dataclass(slots=True)
class Run:
    """The state of one question while it is being answered."""

    question: str
    scope: Scope
    record: dict[str, Any] = field(default_factory=dict)  # for the query log
    shown: str = ""  # fixed text already sent to the user
    sent_anything: bool = False  # any text at all is on the user's screen
    answered_parts: int = 0
    no_submissions: bool = False
    rep_scores: dict[str, float] = field(default_factory=dict)  # best score per Rep
    cited_reps: set[str] = field(default_factory=set)
    # What code answered from the records, and the citations it sent for it.
    answered_records: tuple[str, ...] = ()
    record_citations: tuple[CitationEvent, ...] = ()
    outcome: str = "error"
    tier: str | None = None

    def finish(self, outcome: str, tier: str | None) -> None:
        self.outcome, self.tier = outcome, tier


@dataclass(frozen=True, slots=True)
class Found:
    """Search results together with what is needed to cite them."""

    sources: list[Source]
    assets: dict[str, AssetInfo]

    def citations(self, answer: str = "") -> list[Citation]:
        return [citation_of(source, self.assets, answer) for source in self.sources]

    def texts(self) -> list[str]:
        return [
            text
            for source, citation in zip(self.sources, self.citations(), strict=True)
            for text in texts_of(source, citation.label)
        ]


def _trace(step: str, detail: str) -> TraceEvent:
    return TraceEvent(step=step, detail=detail)


def _say(run: Run, text: str) -> TokenEvent:
    """Send a fixed text (written by code, not by the AI)."""
    if run.sent_anything:
        text = PARAGRAPH + text
    run.shown += text
    run.sent_anything = True
    return TokenEvent(text=text)


def _stream(run: Run, chunks: Iterable[str]) -> Iterator[TokenEvent]:
    """Send AI text as it arrives, as a new paragraph when text is already shown."""
    first = True
    for chunk in chunks:
        yield TokenEvent(
            text=(PARAGRAPH if first and run.sent_anything else "") + chunk
        )
        first = False
    if not first:
        run.sent_anything = True


def _citation_event(index: int, citation: Citation) -> CitationEvent:
    return CitationEvent(
        index=index,
        file_name=citation.file_name,
        location=citation.location,
        kind=citation.kind,
        asset_id=citation.asset_id,
        has_file=citation.has_file,
        has_thumbnail=citation.has_thumbnail,
        label=citation.label,
        page=citation.page,
        excerpt=citation.excerpt,
    )


# --- paths without a search ---


def _refuse_without_search(
    settings: Settings, classified: ClassifierResult, run: Run
) -> Iterator[StreamEvent]:
    """Off-topic questions and questions about another person. Yields nothing otherwise."""
    if classified.category == "off_topic":
        yield _say(run, settings.search_boundary_text)
        yield _trace("route", "Outside professional scope. No search was made.")
        run.finish("refused", "search_boundary")
    elif classified.about_other_person:
        yield _say(run, settings.proprietary_text)
        yield _trace("route", "About another person's work. No search was made.")
        run.finish("refused", "proprietary_guardrail")


def _scores_part(connection: psycopg.Connection, run: Run) -> Iterator[StreamEvent]:
    """Score questions: read the numbers from the database; code writes the text."""
    scores = structured.load_scores(connection, run.scope)
    if not scores:
        run.no_submissions = True
        return
    yield _say(run, structured.scores_answer(scores))
    assets = load_asset_info(
        connection, [row.asset_id for row in scores], run.scope.company_id
    )
    run.record_citations = tuple(
        CitationEvent(
            index=index,
            file_name="Coach feedback",
            location=row.rep_title,
            kind="feedback",
            asset_id=row.asset_id,
            has_thumbnail=bool(
                (info := assets.get(row.asset_id)) and info.has_thumbnail
            ),
            label=f"[Coach feedback: {row.rep_title}]",
        )
        for index, row in enumerate(scores, start=1)
    )
    yield from run.record_citations
    run.answered_records += ("scores",)
    yield _trace("scores", f"Read {len(scores)} score(s) from your feedback.")
    run.answered_parts += 1
    run.tier = "structured"


def _plays_part(connection: psycopg.Connection, run: Run) -> Iterator[StreamEvent]:
    """ "Which Plays do I have?": read from the database; code writes the text."""
    plays = structured.load_plays(connection, run.scope)
    yield _say(run, structured.plays_answer(plays))
    yield _trace("plays", f"Read {len(plays)} assignment(s).")
    run.answered_records += ("assigned Plays",)
    run.answered_parts += 1
    run.tier = "structured"


# --- the search path ---


def _kinds_to_search(
    connection: psycopg.Connection, classified: ClassifierResult, run: Run
) -> set[str]:
    """Which kinds of content this question may search."""
    if classified.category == "general":
        return {SOURCE_KNOWLEDGE}
    kinds = {
        kind for kind in (SOURCE_KNOWLEDGE, SOURCE_HISTORY) if kind in classified.needs
    }
    if kinds == {SOURCE_HISTORY} and not structured.count_submissions(
        connection, run.scope
    ):
        run.no_submissions = True
        return set()
    return kinds


def _retrieve(
    engine: Engine, scope: Scope, query: str, kinds: set[str]
) -> list[Source]:
    """One search per kind, merged best first. Each kind keeps its best source."""
    limit = engine.settings.top_sources
    vector = engine.embedder.embed([query])[0]
    per_kind = [
        search(
            engine.qdrant,
            engine.settings.qdrant_collection,
            scope,
            vector,
            limit=limit,
            only=frozenset({kind}),
        )
        for kind in sorted(kinds)
    ]
    merged = sorted(
        (source for found in per_kind for source in found),
        key=lambda source: source.score,
        reverse=True,
    )
    chosen = merged[:limit]
    for found in per_kind:
        if found and found[0] not in chosen:
            chosen[-1] = found[0]
    return sorted(chosen, key=lambda source: source.score, reverse=True)


def _usable(
    settings: Settings,
    found: Found,
    names: list[str],
    profile: UserProfile,
    run: Run,
) -> Iterator[StreamEvent | bool]:
    """Checks before the writer is called. The last item says whether to go on."""
    sources = found.sources
    top = sources[0].score if sources else 0.0
    run.record.update(sources=len(sources), top_score=round(top, 3))
    yield _trace(
        "search",
        f"Found {len(sources)} source(s) in your allowed content."
        f" Best match score: {top:.2f} (limit {settings.grounding_threshold:.2f}).",
    )
    if not sources or top < settings.grounding_threshold:
        yield False
        return
    if settings.name_check_mode != "off" and names:
        missing = missing_names(names, [*found.texts(), *profile.known_terms])
        run.record["missing_names"] = missing
        if missing:
            yield _trace(
                "names",
                f"A name in the question is not in your sources: {', '.join(missing)}.",
            )
            if settings.name_check_mode == "block":
                yield False
                return
    yield True


def _answer_checks(settings: Settings, text: str, found: Found, run: Run) -> list[str]:
    """Check a finished answer. Returns findings; sets `blocked` in the log record."""
    findings: list[str] = []
    blocked = False
    if answer_v1.SENTINEL in text:
        findings.append("the writer withdrew its answer")
        blocked = True

    bad_numbers: set[str] = set()
    if settings.number_check_mode != "off":
        bad_numbers = unsupported_numbers(text, found.texts())
        if bad_numbers:
            findings.append(f"numbers not in the sources: {sorted(bad_numbers)}")
            blocked = blocked or settings.number_check_mode == "block"

    cited = cited_indices(text)
    bad_citations = invalid_citations(
        text, len(found.sources), first=len(run.record_citations) + 1
    )
    if settings.citation_check_mode != "off":
        if bad_citations:
            marks = ", ".join(f"[{index}]" for index in bad_citations)
            findings.append(f"citations that point to no source: {marks}")
        if not cited:
            findings.append("the answer cites no source")
        if (bad_citations or not cited) and settings.citation_check_mode == "block":
            blocked = True

    run.record.update(
        unsupported_numbers=sorted(bad_numbers),
        invalid_citations=bad_citations,
        cited=cited,
        answer_chars=len(text),
        blocked_after_stream=blocked,
    )
    return findings


def _grounded(engine: Engine, found: Found, run: Run) -> Iterator[StreamEvent | bool]:
    """Stream a grounded answer. The last item is True (answered) or False (no answer)."""
    labels = [citation.source_label for citation in found.citations()]
    # Search sources are numbered after the citations already sent for the records.
    first = len(run.record_citations) + 1
    user_text = answer_v1.grounded_user_text(
        run.question, sources_block(found.sources, labels, first)
    )
    instructions = answer_v1.grounded_instructions(run.answered_records)
    guard = SentinelGuard(engine.writer.stream(instructions, user_text))
    yield from _stream(run, guard)
    text = guard.text

    if guard.refused or not text.strip():
        run.record["writer_refused"] = True
        yield _trace("answer", "The writer found no answer in the sources.")
        yield False
        return

    findings = _answer_checks(engine.settings, text, found, run)
    yield _trace(
        "checks",
        "Number and citation checks passed."
        if not findings
        else "Check findings: " + "; ".join(findings) + ".",
    )
    if run.record["blocked_after_stream"]:
        yield ReplaceEvent(text=run.shown)
        yield from run.record_citations  # "replace" removed them from the screen
        run.sent_anything = bool(run.shown)
        yield False
        return

    citations = found.citations(text)
    for index in cited_indices(text):
        position = index - first
        if 0 <= position < len(citations):
            rep_id = found.sources[position].rep_id
            if rep_id:
                run.cited_reps.add(rep_id)
            yield _citation_event(index, citations[position])
    yield True


def _search_part(
    engine: Engine,
    connection: psycopg.Connection,
    classified: ClassifierResult,
    profile: UserProfile,
    kinds: set[str],
    run: Run,
) -> Iterator[StreamEvent]:
    """Search, check, and write a grounded answer if the sources allow it."""
    sources = _retrieve(engine, run.scope, classified.search_query, kinds)
    assets = load_asset_info(
        connection,
        [source.asset_id for source in sources if source.asset_id],
        run.scope.company_id,
    )
    found = Found(sources, assets)
    for source in sources:  # best first, so the first score of a Rep is its best
        if source.rep_id:
            run.rep_scores.setdefault(source.rep_id, source.score)

    go_on = False
    for item in _usable(engine.settings, found, classified.names, profile, run):
        if isinstance(item, bool):
            go_on = item
        else:
            yield item
    if not go_on:
        return

    for item in _grounded(engine, found, run):
        if isinstance(item, bool):
            if item:
                run.answered_parts += 1
                run.tier = run.tier or "grounded"
        else:
            yield item


def _general_fallback(engine: Engine, run: Run) -> Iterator[StreamEvent]:
    """General sales question with nothing in the materials: disclaimer, then advice."""
    yield _say(run, engine.settings.fallback_disclaimer)
    chunks = engine.writer.stream(
        answer_v1.GENERAL_INSTRUCTIONS, answer_v1.general_user_text(run.question)
    )
    yield from _stream(run, chunks)
    yield _trace("route", "Nothing in your materials. General advice was given.")
    run.finish("answered", "general_fallback")


# --- after the answer ---


def _recommended(item: Recommendation) -> RecommendedRep:
    rep = item.rep
    return RecommendedRep(
        rep_id=rep.rep_id,
        title=rep.title,
        play_title=rep.play_title,
        rep_type=rep.rep_type,
        reason=item.reason,
        task=rep.task,
        asset_id=rep.asset_id,
        has_file=rep.has_file,
        has_thumbnail=rep.has_thumbnail,
    )


def _recommendations(engine: Engine, run: Run) -> Iterator[RecommendationsEvent]:
    """Reps to look at next. A failure here is logged and never spoils the answer."""
    try:
        with engine.connect(run.scope.user_id) as connection:
            reps = load_reps(connection, run.scope)
        chosen = recommend(
            reps,
            run.rep_scores,
            frozenset(run.cited_reps),
            engine.settings.grounding_threshold,
        )
        items = tuple(_recommended(item) for item in chosen)
    except Exception:
        logger.exception("recommendations failed")
        return
    if items:
        yield RecommendationsEvent(items=items)


# --- the whole path ---


def _answer(engine: Engine, run: Run) -> Iterator[StreamEvent]:
    """One question from start to end.

    1. A plain greeting gets a fixed reply.
    2. The classifier labels the question.
    3. Off-topic and questions about another person are refused without a search.
    4. Scores and Plays come from fixed database queries.
    5. Everything else is searched inside the user's scope, checked and answered.
    6. When nothing was answered: general advice or a fixed refusal.
    7. An answer from the user's content ends with recommended Reps.
    """
    scope = run.scope
    if is_greeting(run.question):
        # Not a question: no AI model, no search, no database read.
        yield _trace("classify", "A greeting, not a question. Nothing was searched.")
        yield _say(run, engine.settings.greeting_text)
        run.finish("answered", "greeting")
        return
    with engine.connect(scope.user_id) as connection:
        # Values saved on the settings page apply from this question on.
        settings = effective_settings(connection, engine.settings)
        engine = replace(engine, settings=settings)
        profile = load_profile(connection, scope)
        classified = engine.classifier.classify(
            run.question, profile.known_terms, profile.display_name
        )
        run.record.update(
            category=classified.category,
            needs=list(classified.needs),
            about_other_person=classified.about_other_person,
            has_off_topic_part=classified.has_off_topic_part,
        )
        needs = f" ({', '.join(classified.needs)})" if classified.needs else ""
        yield _trace("classify", f"Question type: {classified.category}{needs}.")

        yield from _refuse_without_search(settings, classified, run)
        if run.tier:
            return

        yield _trace(
            "access",
            f"Search limited to {len(scope.play_ids)} assigned Play(s) of your company"
            " and your own practice history.",
        )
        if "performance" in classified.needs:
            yield from _scores_part(connection, run)
        if "my_plays" in classified.needs:
            yield from _plays_part(connection, run)

        kinds = _kinds_to_search(connection, classified, run)
        if kinds:
            yield from _search_part(engine, connection, classified, profile, kinds, run)

    if classified.category == "general" and not run.answered_parts:
        yield from _general_fallback(engine, run)
    elif not run.answered_parts:
        if run.no_submissions:
            yield _say(run, settings.no_submissions_text)
            run.finish("refused", "no_submissions")
        else:
            yield _say(run, settings.proprietary_text)
            run.finish("refused", "proprietary_guardrail")
        yield _trace("route", "No grounded answer in your allowed content.")
    else:
        if classified.has_off_topic_part:
            yield _say(run, settings.mixed_note_text)
        run.outcome = "answered"
        yield from _recommendations(engine, run)


def answer_events(
    engine: Engine, scope: Scope, question: str, door: str = "web"
) -> Iterator[StreamEvent]:
    """Trace one question while preserving the streaming API and entry-point log."""
    yield from trace_events(
        engine.settings, question, _answer_events(engine, scope, question, door)
    )


def _answer_events(
    engine: Engine, scope: Scope, question: str, door: str = "web"
) -> Iterator[StreamEvent]:
    """All events for one question. Always ends with exactly one `done` event.

    `door` only goes into the query log: where the question came from.
    """
    started = time.perf_counter()
    run = Run(
        question=question,
        scope=scope,
        record={
            "door": door,
            "user_id": scope.user_id,
            "company_id": scope.company_id,
            "plays": len(scope.play_ids),
            "query": question,
            "classifier_prompt": classifier_v1.VERSION,
            "answer_prompt": answer_v1.VERSION,
        },
    )
    try:
        yield from _answer(engine, run)
    except Exception as error:
        logger.exception("search failed")
        run.finish("error", None)
        run.record["error"] = type(error).__name__
        yield ErrorEvent(message=FAILURE_MESSAGE)
    finally:
        run.record.update(
            outcome=run.outcome,
            tier=run.tier,
            latency_ms=round((time.perf_counter() - started) * 1000),
        )
        record_trace_result(run.record)
        write_query_log(run.record)
    yield DoneEvent(outcome=run.outcome, tier=run.tier)
