"""Shared data shapes: API envelope, search request and the events of the answer stream.

The frontend mirrors these in `frontend/lib/types.ts`. Change both together.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class FrozenModel(BaseModel):
    """Base for immutable models."""

    model_config = ConfigDict(frozen=True)


class ApiEnvelope[T](FrozenModel):
    """Every non-stream response has this form."""

    success: bool
    data: T | None = None
    error: str | None = None


class SearchRequest(FrozenModel):
    query: str


class TranscriptData(FrozenModel):
    """The text of a spoken question."""

    text: str


class DependencyStatus(FrozenModel):
    postgres: Literal["up", "down"]
    qdrant: Literal["up", "down"]


class HealthData(FrozenModel):
    status: Literal["ok", "degraded"]
    ai_mode: Literal["fake", "live"]
    dependencies: DependencyStatus
    # "on" when the API uses its own limited database account.
    row_level_security: Literal["on", "off"] = "off"


# --- Stream events (one SSE event each) ---


class TokenEvent(FrozenModel):
    """The next piece of answer text."""

    type: Literal["token"] = "token"
    text: str


class CitationEvent(FrozenModel):
    """One source used by the answer."""

    type: Literal["citation"] = "citation"
    index: int
    file_name: str
    location: str
    kind: str
    asset_id: str | None = None
    has_file: bool = False
    has_thumbnail: bool = False
    # The full citation text, for example "[amproxin_guide.pdf: Page 1 – Table 1]".
    label: str = ""
    page: int | None = None  # the PDF page, so the file can open there
    excerpt: str = ""  # the exact text the citation points at, shortened


class TraceEvent(FrozenModel):
    """One step the engine took, for the collapsible trace panel."""

    type: Literal["trace"] = "trace"
    step: str
    detail: str


class ReplaceEvent(FrozenModel):
    """Throw away the answer text shown so far and show this text instead.

    Sent when a check fails after the answer was already streamed.
    """

    type: Literal["replace"] = "replace"
    text: str


class ErrorEvent(FrozenModel):
    """A friendly error message. Technical details go to the log only."""

    type: Literal["error"] = "error"
    message: str


class RecommendedRep(FrozenModel):
    """One Rep the user could look at next."""

    rep_id: str
    title: str
    play_title: str
    rep_type: Literal["watch", "practice"]
    reason: str  # why it is suggested, written by code
    task: str  # what the Rep asks the user to do
    asset_id: str | None = None
    has_file: bool = False
    has_thumbnail: bool = False


class RecommendationsEvent(FrozenModel):
    """Reps from the user's own Plays. Sent once, after an answer from their content."""

    type: Literal["recommendations"] = "recommendations"
    items: tuple[RecommendedRep, ...]


class DoneEvent(FrozenModel):
    """Always the last event of a stream."""

    type: Literal["done"] = "done"
    outcome: Literal["answered", "refused", "error"]
    # Which path produced the result.
    tier: (
        Literal[
            "grounded",
            "structured",
            "general_fallback",
            "search_boundary",
            "proprietary_guardrail",
            "no_submissions",
            "greeting",
        ]
        | None
    ) = None


type StreamEvent = (
    TokenEvent
    | CitationEvent
    | TraceEvent
    | ReplaceEvent
    | RecommendationsEvent
    | ErrorEvent
    | DoneEvent
)
