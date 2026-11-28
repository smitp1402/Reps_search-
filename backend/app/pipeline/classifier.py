"""Label a question so that fixed code paths can handle it.

The classifier decides the route only. It can never widen access: what a user may
see is decided in code from the user ID (see app/access/scope.py).
"""

import logging
import re
from collections.abc import Callable, Sequence
from typing import Literal, Protocol

from pydantic import ValidationError

from app.core.schemas import FrozenModel
from app.llm.prompts import classifier_v1

logger = logging.getLogger(__name__)

Category = Literal["company", "general", "off_topic"]
Need = Literal["knowledge", "history", "performance", "my_plays"]

MAX_ATTEMPTS = 2

# Takes (instructions, user text) and returns the model's raw JSON text.
Complete = Callable[[str, str], str]


class ClassifierResult(FrozenModel):
    """The fixed form the classifier fills in. Anything else is rejected."""

    category: Category
    needs: list[Need]
    has_off_topic_part: bool
    about_other_person: bool
    names: list[str]
    search_query: str


# Used when the classifier fails. It forces grounding in the user's own content,
# so a failure can never lead to an answer from the model's general knowledge.
SAFE_DEFAULT = ClassifierResult(
    category="company",
    needs=["knowledge", "history"],
    has_off_topic_part=False,
    about_other_person=False,
    names=[],
    search_query="",
)


class Classifier(Protocol):
    """Reads a question and fills a fixed form: type, needs, names, search text.

    It only chooses the path. It never decides what the user may see.
    """

    def classify(
        self, question: str, known_terms: Sequence[str], user_name: str = ""
    ) -> ClassifierResult: ...


def _unique(values: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    kept = []
    for value in values:
        cleaned = value.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            kept.append(cleaned)
    return kept


def normalize(result: ClassifierResult, question: str) -> ClassifierResult:
    """Make the fields agree with each other. Returns a new result."""
    is_company = result.category == "company"
    needs = _unique(result.needs) if is_company else []
    if is_company and not needs:
        needs = ["knowledge"]
    return result.model_copy(
        update={
            "needs": needs,
            "names": _unique(result.names),
            "about_other_person": result.about_other_person and is_company,
            "search_query": result.search_query.strip() or question.strip(),
        }
    )


class LlmClassifier:
    """Asks the model for the form, checks it, and tries once more if it is invalid."""

    def __init__(self, complete: Complete) -> None:
        self._complete = complete

    def classify(
        self, question: str, known_terms: Sequence[str], user_name: str = ""
    ) -> ClassifierResult:
        user_text = classifier_v1.user_text(question, list(known_terms), user_name)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                raw = self._complete(classifier_v1.INSTRUCTIONS, user_text)
                return normalize(ClassifierResult.model_validate_json(raw), question)
            except ValidationError:
                logger.warning(
                    "classifier returned an invalid form (attempt %d)", attempt
                )
            except Exception as error:  # noqa: BLE001 - any AI failure ends in the safe default
                logger.warning(
                    "classifier call failed (attempt %d): %s",
                    attempt,
                    type(error).__name__,
                )
        return normalize(SAFE_DEFAULT, question)


OFF_TOPIC_WORDS = re.compile(r"\b(joke|j0ke|cake|recipe|weather|song|poem|football)\b")
PERFORMANCE_WORDS = re.compile(r"\b(score|scored|scores|average|improve|improved)\b")
PLAYS_WORDS = re.compile(r"\b(plays?|assigned|complete)\b")
HISTORY_WORDS = re.compile(r"\b(i|my|me)\b")
NAME = re.compile(r"\b[A-Z][A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b")
GENERAL_STARTS = ("how do i", "how can i", "how should i", "what is a good way")


class FakeClassifier:
    """Simple word rules. Used without an API key (AI_MODE=fake) and in tests."""

    def classify(
        self, question: str, known_terms: Sequence[str], user_name: str = ""
    ) -> ClassifierResult:
        text = question.lower()
        names = [name for name in NAME.findall(question)[1:] if len(name) > 2]

        def result(category: Category, needs: list[Need]) -> ClassifierResult:
            return normalize(
                ClassifierResult(
                    category=category,
                    needs=needs,
                    has_off_topic_part=False,
                    about_other_person=False,
                    names=names if category == "company" else [],
                    search_query=question,
                ),
                question,
            )

        if OFF_TOPIC_WORDS.search(text):
            return result("off_topic", [])
        if PERFORMANCE_WORDS.search(text):
            return result("company", ["performance"])
        if PLAYS_WORDS.search(text) and HISTORY_WORDS.search(text):
            return result("company", ["my_plays"])
        if text.startswith(GENERAL_STARTS) and not names:
            return result("general", [])
        if HISTORY_WORDS.search(text):
            return result("company", ["history"])
        return result("company", ["knowledge"])
