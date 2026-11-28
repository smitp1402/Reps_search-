"""Checks in plain code around the answer writer: numbers, names and citations.

They do not understand meaning. They catch the cheap, clear cases: a number that is
in no source, a name that is in no source, a citation that points to nothing.
"""

import re
from collections.abc import Iterable, Sequence
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher

CITATION = re.compile(r"\[(\d+)\]")
# "1." or "2)" at the start of a line is list numbering, not a fact.
LIST_NUMBERING = re.compile(r"(?m)^\s*\d+[.)]\s")
# A number that does not directly follow a letter (so "V50" and "K2" are skipped).
NUMBER = re.compile(r"(?<![A-Za-z\d.,])\d[\d,]*(?:\.\d+)?")
WORD = re.compile(r"[a-z0-9]+")

NAME_SIMILARITY = 0.8
MIN_PREFIX_CHARS = 4
MIN_NAME_WORD_CHARS = 2


def _normal_number(raw: str) -> str | None:
    try:
        value = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None
    text = format(value.normalize(), "f")
    return text


def numbers_in(text: str) -> set[str]:
    """All numbers in the text as plain values: "94.20%" -> "94.2", "1,250" -> "1250"."""
    cleaned = LIST_NUMBERING.sub(" ", CITATION.sub(" ", text))
    found = (_normal_number(raw) for raw in NUMBER.findall(cleaned))
    return {number for number in found if number is not None}


def unsupported_numbers(answer: str, source_texts: Iterable[str]) -> set[str]:
    """Numbers in the answer that appear in none of the sources."""
    supported: set[str] = set()
    for text in source_texts:
        supported |= numbers_in(text)
    return numbers_in(answer) - supported


def _words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def _word_found(word: str, vocabulary: set[str]) -> bool:
    if word in vocabulary:
        return True
    for candidate in vocabulary:
        if len(word) >= MIN_PREFIX_CHARS and candidate.startswith(word):
            return True
        if (
            abs(len(candidate) - len(word)) <= 2
            and SequenceMatcher(None, word, candidate).ratio() >= NAME_SIMILARITY
        ):
            return True
    return False


def missing_names(names: Sequence[str], source_texts: Iterable[str]) -> list[str]:
    """Names from the question that are in none of the sources.

    Small spelling differences are allowed ("Sentalink" = "Sentilink"), and a short
    form counts when it starts a source word ("strep" = "Streptococcus").
    """
    vocabulary: set[str] = set()
    joined: list[str] = []
    for text in source_texts:
        words = _words(text)
        vocabulary.update(words)
        joined.append("".join(words))
    missing = []
    for name in names:
        words = [w for w in _words(name) if len(w) >= MIN_NAME_WORD_CHARS]
        if not words:
            continue
        whole = "".join(_words(name))
        if any(whole in text for text in joined):
            continue
        if not all(_word_found(word, vocabulary) for word in words):
            missing.append(name)
    return missing


def cited_indices(answer: str) -> list[int]:
    """Source numbers cited as [n], in order of first use."""
    seen: list[int] = []
    for raw in CITATION.findall(answer):
        index = int(raw)
        if index not in seen:
            seen.append(index)
    return seen


def invalid_citations(answer: str, source_count: int, first: int = 1) -> list[int]:
    """Cited numbers that do not point to one of the given sources.

    The sources are numbered from `first` on.
    """
    allowed = range(first, first + source_count)
    return [i for i in cited_indices(answer) if i not in allowed]
