"""Recognising a plain greeting such as "Hello" or "Good morning".

A greeting is not a question, so nothing is searched and no AI model is asked: code
answers with one fixed, friendly sentence. Anything with more in it than a greeting
("Hi, what is the PUE?") is not handled here and goes down the normal path.
"""

import re

MAX_WORDS = 6

_REPEATED = re.compile(r"(.)\1+")
_WORD = re.compile(r"[a-z]+")


def _squeeze(word: str) -> str:
    """ "helllo" -> "helo". Makes stretched or doubled letters compare equal."""
    return _REPEATED.sub(r"\1", word)


# A greeting must contain at least one of these words ...
_CORE = frozenset(
    _squeeze(word)
    for word in (
        "hi",
        "hello",
        "hey",
        "hiya",
        "howdy",
        "greetings",
        "morning",
        "afternoon",
        "evening",
    )
)
# ... and may contain only core words and these.
_FILLER = frozenset(
    _squeeze(word)
    for word in ("good", "there", "how", "are", "you", "doing", "today", "team")
)
_WHOLE_PHRASES = frozenset({("how", "are", "you"), ("how", "are", "you", "doing")})


def is_greeting(question: str) -> bool:
    """True when the text is only a greeting. Punctuation, case and emoji do not matter."""
    words = [_squeeze(word) for word in _WORD.findall(question.lower())]
    if not words or len(words) > MAX_WORDS:
        return False
    if tuple(words) in _WHOLE_PHRASES:
        return True
    return any(word in _CORE for word in words) and all(
        word in _CORE or word in _FILLER for word in words
    )
