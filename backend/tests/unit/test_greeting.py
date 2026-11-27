"""A greeting is recognised by code, before any AI model or search is used."""

import pytest

from app.pipeline.greeting import is_greeting


@pytest.mark.parametrize(
    "text",
    [
        "Hello",
        "hi",
        "Hey!",
        "Helllo",
        "heyyy",
        "HELLO!!!",
        "hi there",
        "Hello, how are you?",
        "good morning",
        "Good evening!",
        "how are you",
        "  hiya  ",
        "hello 👋",
    ],
)
def test_greetings_are_recognised(text):
    assert is_greeting(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "Hi, what is the PUE of GridMaster?",
        "hello what's my average score",
        "What are the key selling points of Amproxin?",
        "good",
        "you",
        "how are my scores",
        "morning routine for sales calls",
        "tell me a joke",
        "hi " * 10,
        "high",
        "hey what Plays am I assigned?",
    ],
)
def test_real_questions_and_other_text_are_not_greetings(text):
    assert is_greeting(text) is False
