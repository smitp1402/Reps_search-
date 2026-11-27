"""The scenario checker itself. A wrong checker would give false confidence."""

from app.core.config import Settings
from app.core.schemas import CitationEvent
from evals.harness import Outcome
from evals.run_golden import _has_groups, check

SETTINGS = Settings(_env_file=None, ai_mode="fake")


def outcome(text: str, tier: str, labels: tuple[str, ...] = ()) -> Outcome:
    citations = tuple(
        CitationEvent(index=i, file_name="f", location="l", kind="pdf", label=label)
        for i, label in enumerate(labels, start=1)
    )
    return Outcome(text, "answered", tier, citations, None, 0.1, 0.2)


def test_every_group_needs_one_of_its_texts() -> None:
    assert _has_groups(["up to 32 percent"], [["32%", "32 percent"]]) is True
    assert _has_groups(["24.5 and 21.8"], [["24.5"], ["21.8"], ["11.02"]]) is False


def test_grounded_scenario_passes_with_fact_and_citation() -> None:
    scenario = {
        "tier": ["grounded"],
        "facts": [["94.2"]],
        "cites": [["guide.pdf: Page 1"]],
    }
    good = outcome("It is 94.2% [1].", "grounded", ("[guide.pdf: Page 1 – Table 1]",))

    assert check(scenario, good, SETTINGS) == {
        "routing": True,
        "key_fact": True,
        "citation": True,
    }


def test_wrong_fact_wrong_citation_and_wrong_path_are_each_reported() -> None:
    scenario = {"tier": ["grounded"], "facts": [["94.2"]], "cites": [["guide.pdf"]]}
    bad = outcome("It is 88.5% [1].", "general_fallback", ("[other.pdf: Page 1]",))

    assert check(scenario, bad, SETTINGS) == {
        "routing": False,
        "key_fact": False,
        "citation": False,
    }


def test_fixed_text_must_match_exactly_and_have_no_citation() -> None:
    scenario = {"tier": ["proprietary_guardrail"], "fixed": "proprietary_text"}
    exact = outcome(SETTINGS.proprietary_text, "proprietary_guardrail")
    almost = outcome(SETTINGS.proprietary_text + " Sorry!", "proprietary_guardrail")
    cited = outcome(SETTINGS.proprietary_text, "proprietary_guardrail", ("[a.pdf]",))

    assert all(check(scenario, exact, SETTINGS).values())
    assert check(scenario, almost, SETTINGS)["fixed_text"] is False
    assert check(scenario, cited, SETTINGS)["no_citations"] is False


def test_disclaimer_at_the_start_and_note_at_the_end() -> None:
    fallback = {"tier": ["general_fallback"], "starts_with": "fallback_disclaimer"}
    mixed = {"tier": ["grounded"], "ends_with": "mixed_note_text"}

    assert check(
        fallback,
        outcome(SETTINGS.fallback_disclaimer + "\n\nTips.", "general_fallback"),
        SETTINGS,
    )["fixed_text"]
    assert not check(fallback, outcome("Tips.", "general_fallback"), SETTINGS)[
        "fixed_text"
    ]
    assert check(
        mixed,
        outcome("94.2% [1].\n\n" + SETTINGS.mixed_note_text, "grounded"),
        SETTINGS,
    )["fixed_text"]
