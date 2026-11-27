"""Checks that run in plain code around the answer writer. No AI, no database."""

import pytest

from app.pipeline.checks import (
    cited_indices,
    invalid_citations,
    missing_names,
    numbers_in,
    unsupported_numbers,
)

# --- numbers ---


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The rate is 94.2%.", {"94.2"}),
        ("up to 32 percent", {"32"}),
        ("a 15x increase", {"15"}),
        ("from 24.5°C to 21.8°C", {"24.5", "21.8"}),
        ("costs $1,250,000 per year", {"1250000"}),
        ("94.20% and 094", {"94.2", "94"}),
        ("a drop of -11.02%", {"11.02"}),
        ("250mg, 500mg, 750mg", {"250", "500", "750"}),
    ],
)
def test_numbers_are_found_and_normalized(text, expected) -> None:
    assert numbers_in(text) == expected


def test_citation_markers_are_not_numbers() -> None:
    assert numbers_in("The rate is 94.2% [1] and 88.5% [2][12].") == {"94.2", "88.5"}


def test_digits_inside_names_are_not_numbers() -> None:
    assert numbers_in("The V50 of Hexenon-X and the K2 unit") == set()


def test_list_numbering_is_not_a_number() -> None:
    answer = "Steps:\n1. Listen first.\n2. Ask why.\n3) Offer 20% less."

    assert numbers_in(answer) == {"20"}


def test_number_present_in_sources_is_supported() -> None:
    sources = ["Eradication Rate (Amproxin): 94.2%; Standard Macrolide: 88.5%"]

    assert unsupported_numbers("Amproxin reaches 94.2 percent [1].", sources) == set()


def test_number_absent_from_sources_is_reported() -> None:
    sources = ["Eradication Rate (Amproxin): 94.2%"]

    assert unsupported_numbers("It reaches 94.2% and 99% [1].", sources) == {"99"}


def test_same_value_in_another_form_is_supported() -> None:
    assert unsupported_numbers("about 32%", ["up to 32 percent"]) == set()
    assert unsupported_numbers("1,250 units", ["1250 units"]) == set()


# --- names ---

GRIDMASTER = [
    "GridMaster achieves a PUE of 1.12 with K-Logic processors.",
    "gridmaster_blueprint.json",
]


def test_name_in_the_sources_is_not_missing() -> None:
    assert missing_names(["GridMaster"], GRIDMASTER) == []


def test_name_absent_from_the_sources_is_missing() -> None:
    assert missing_names(["Lydrenex", "GridMaster"], GRIDMASTER) == ["Lydrenex"]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Sentalink", "Sentilink acts as the Insight Bridge."),
        ("hexanon", "Hexenon-X ballistic armor plating"),
        ("strep pneumonia", "Specific Pathogen: Streptococcus pneumoniae"),
        ("Hexenon-X", "the HEXENON-X strike face"),
        ("K Stream", "K-Stream traffic shield"),
        ("GridMaster", "file gridmaster_blueprint.json"),
    ],
)
def test_small_spelling_differences_are_allowed(name, text) -> None:
    assert missing_names([name], [text]) == []


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Harvey", "Hello, I'm pitching GridMaster to a Tier-IV Data Center CTO."),
        ("Lydrenex", "Amproxin is Veldra's flagship antibiotic."),
        ("Vax-Alpha", "Hexenon-X ballistic armor plating, alpha test"),
        ("Nuvia", "Somnirel reduces sleep latency."),
    ],
)
def test_different_names_are_missing(name, text) -> None:
    assert missing_names([name], [text]) == [name]


def test_every_word_of_a_name_must_be_found() -> None:
    assert missing_names(["Zaloric Forte"], ["Zaloric is a muscle relaxant"]) == [
        "Zaloric Forte"
    ]


def test_no_names_means_nothing_is_missing() -> None:
    assert missing_names([], GRIDMASTER) == []


# --- citations ---


def test_cited_indices_are_read_in_order_without_repeats() -> None:
    assert cited_indices("First [2]. Then [1][2]. And [3].") == [2, 1, 3]


def test_citations_outside_the_source_list_are_invalid() -> None:
    assert invalid_citations("See [1] and [4] and [0].", source_count=3) == [4, 0]


def test_answer_without_citations() -> None:
    assert cited_indices("No sources here.") == []
    assert invalid_citations("No sources here.", source_count=3) == []
