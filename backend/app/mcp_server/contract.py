"""What the MCP tools return. No user ID, internal ID or file path is ever included."""

from datetime import date
from typing import Literal

from app.core.schemas import FrozenModel


class Passage(FrozenModel):
    citation: str  # for example "[amproxin_guide.pdf: Page 1 – Table 1]"
    text: str


class SearchResult(FrozenModel):
    results: tuple[Passage, ...]  # best first, empty when nothing is good enough
    note: str  # how the caller should use the results


class AnswerCitation(FrozenModel):
    number: int  # the [number] used in the answer text
    citation: str


class AnswerResult(FrozenModel):
    """The finished, checked answer: never text that a check threw away."""

    outcome: Literal["answered", "refused"]
    tier: str | None  # which path produced it, for example "grounded"
    answer: str
    citations: tuple[AnswerCitation, ...]


class Score(FrozenModel):
    rep_title: str
    score: int  # out of 10
    submitted_on: date


class ScoreResult(FrozenModel):
    count: int
    average: float | None  # None when there is no practice yet
    scores: tuple[Score, ...]
