"""Votes and corrections that users give on answers.

Saved as given; they do not change any answer. The user and company come from the
request's scope, never from the request body. Row-level security checks them again.
"""

import json
from typing import Literal

import psycopg
from pydantic import ConfigDict, Field, field_validator, model_validator

from app.access.scope import Scope
from app.core.schemas import FrozenModel

MAX_QUESTION_CHARS = 500
MAX_ANSWER_CHARS = 5000
MAX_CORRECTION_CHARS = 1000
MAX_CITATIONS = 20
MAX_CITATION_CHARS = 300

INSERT = """
    INSERT INTO answer_feedback
        (user_id, company_id, question, answer, tier, citations, vote, correction)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


class FeedbackRequest(FrozenModel):
    """One vote and/or correction on one answer the user saw."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    answer: str = Field(min_length=1, max_length=MAX_ANSWER_CHARS)
    tier: str | None = Field(default=None, max_length=40)
    citations: list[str] = Field(default_factory=list, max_length=MAX_CITATIONS)
    vote: Literal["up", "down"] | None = None
    correction: str | None = Field(default=None, max_length=MAX_CORRECTION_CHARS)

    @field_validator("correction")
    @classmethod
    def trim_correction(cls, value: str | None) -> str | None:
        trimmed = (value or "").strip()
        return trimmed or None

    @field_validator("citations")
    @classmethod
    def short_citations(cls, value: list[str]) -> list[str]:
        if any(len(label) > MAX_CITATION_CHARS for label in value):
            raise ValueError(
                f"each citation has at most {MAX_CITATION_CHARS} characters"
            )
        return value

    @model_validator(mode="after")
    def vote_or_correction(self) -> "FeedbackRequest":
        if self.vote is None and self.correction is None:
            raise ValueError("give a vote or a correction")
        return self


class FeedbackSaved(FrozenModel):
    saved: bool


def save_feedback(
    connection: psycopg.Connection, scope: Scope, feedback: FeedbackRequest
) -> None:
    connection.execute(
        INSERT,
        [
            scope.user_id,
            scope.company_id,
            feedback.question,
            feedback.answer,
            feedback.tier,
            json.dumps(feedback.citations, ensure_ascii=False),
            feedback.vote,
            feedback.correction,
        ],
    )
    connection.commit()
