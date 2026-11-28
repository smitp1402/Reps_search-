"""Citation labels in the form the brief asks for."""

from app.pipeline.citations import EXCERPT_MAX_CHARS, AssetInfo, citation_of
from app.pipeline.retriever import Match, Source


def source(kind: str, file_name: str | None = None, **extra) -> Source:
    values = {
        "chunk_id": "x",
        "score": 0.7,
        "kind": kind,
        "source": "knowledge",
        "text": "text",
        "company_id": "c1",
        "file_name": file_name,
        "asset_id": "a1",
    }
    return Source(**{**values, **extra})


def match(kind: str, score: float, text: str = "t", **extra) -> Match:
    return Match(chunk_id="m", kind=kind, score=score, text=text, **extra)


def test_pdf_page_with_a_matching_table_row() -> None:
    row = match("table_row", 0.7, table_title="Table 1: Efficacy vs. Common Pathogens")
    cited = citation_of(
        source("pdf_page", "amproxin_guide.json", page=1, matches=(row,)),
        {"a1": AssetInfo(type="pdf", has_file=True)},
    )

    assert cited.label == "[amproxin_guide.pdf: Page 1 – Table 1]"
    assert cited.file_name == "amproxin_guide.pdf"
    assert cited.location == "Page 1 – Table 1"
    assert cited.kind == "pdf"
    assert cited.has_file is True


def test_pdf_page_without_a_table_match_cites_the_page_only() -> None:
    section = match("section", 0.6, heading="2. Clinical Efficacy")
    cited = citation_of(
        source("pdf_page", "amproxin_guide.json", page=2, matches=(section,)), {}
    )

    assert cited.label == "[amproxin_guide.pdf: Page 2]"


def test_section_that_matches_better_than_a_table_wins() -> None:
    row = match("table_row", 0.4, table_title="Table 2: Costs")
    section = match("section", 0.6, heading="1. Overview")
    cited = citation_of(
        source("pdf_page", "guide.json", page=3, matches=(row, section)), {}
    )

    assert cited.label == "[guide.pdf: Page 3]"


def test_pdf_read_as_one_document_has_no_page() -> None:
    cited = citation_of(source("document", "zaloric_moa.json"), {})

    assert cited.label == "[zaloric_moa.pdf: Document]"


def test_audio_submission_cites_the_best_segment() -> None:
    segments = (
        match("segment", 0.3, start="00:00", end="00:12"),
        match("segment", 0.6, start="00:26", end="00:38"),
    )
    cited = citation_of(
        source("transcript", "kyb_user_sub_1.json", source="history", matches=segments),
        {"a1": AssetInfo(type="audio")},
    )

    assert cited.label == "[Audio: kyb_user_sub_1, 00:26–00:38]"
    assert cited.kind == "audio"


def test_video_with_thumbnail() -> None:
    segment = match("segment", 0.6, start="04:11", end="05:30")
    cited = citation_of(
        source("transcript", "sentilink_ai_speed.json", matches=(segment,)),
        {"a1": AssetInfo(type="video", has_thumbnail=True)},
    )

    assert cited.label == "[Video: sentilink_ai_speed, 04:11–05:30]"
    assert cited.has_thumbnail is True


def test_transcript_without_a_segment_match() -> None:
    cited = citation_of(
        source("transcript", "talk.json"), {"a1": AssetInfo(type="video")}
    )

    assert cited.label == "[Video: talk, full recording]"


def test_image() -> None:
    cited = citation_of(source("image", "plating_layering_schema.json"), {})

    assert cited.label == "[Image: plating_layering_schema]"


def test_coach_feedback_uses_the_rep_title() -> None:
    cited = citation_of(
        source(
            "feedback",
            source="history",
            text='Coach feedback on "Drone Pitch" (score 9/10): Great energy.',
            asset_id=None,
        ),
        {},
    )

    assert cited.label == "[Coach feedback: Drone Pitch]"
    assert cited.asset_id is None


def test_written_submission() -> None:
    cited = citation_of(source("text_submission", "user_submission_009.json"), {})

    assert cited.label == "[Submission: user_submission_009]"


def test_unknown_kind_falls_back_to_the_file_name() -> None:
    cited = citation_of(source("flashcards", "cards.json"), {})

    assert cited.label == "[cards]"


def test_with_an_answer_the_segment_that_holds_its_number_is_cited() -> None:
    """The segment closest to the question is not always where the fact is."""
    segments = (
        match("segment", 0.6, "Today we talk about speed.", start="02:56", end="04:10"),
        match(
            "segment",
            0.4,
            "We saw a 15x increase in Time to First Insight.",
            start="04:11",
            end="05:30",
        ),
    )
    src = source("transcript", "sentilink_ai_speed.json", matches=segments)
    assets = {"a1": AssetInfo(type="video")}

    before = citation_of(src, assets)
    after = citation_of(src, assets, answer="Sentilink showed a 15x increase [1].")

    assert before.label == "[Video: sentilink_ai_speed, 02:56–04:10]"
    assert after.label == "[Video: sentilink_ai_speed, 04:11–05:30]"


def test_with_an_answer_the_table_that_holds_its_number_is_cited() -> None:
    rows = (
        match("table_row", 0.7, "Cost: 12%", table_title="Table 1: Costs"),
        match("table_row", 0.5, "PUE: 1.12", table_title="Table 2: Efficiency"),
    )
    src = source("pdf_page", "guide.json", page=2, matches=rows)

    assert citation_of(src, {}, answer="PUE is 1.12 [1].").label == (
        "[guide.pdf: Page 2 – Table 2]"
    )


def test_two_segments_that_both_hold_the_number_give_one_range() -> None:
    segments = (
        match("segment", 0.3, "Welcome.", start="00:00", end="00:50"),
        match("segment", 0.6, "It is 15 times faster.", start="02:56", end="04:10"),
        match("segment", 0.4, "This 15x increase matters.", start="04:11", end="05:30"),
    )
    src = source("transcript", "sentilink_ai_speed.json", matches=segments)

    cited = citation_of(
        src, {"a1": AssetInfo(type="video")}, answer="A 15x increase [1]."
    )

    assert cited.label == "[Video: sentilink_ai_speed, 02:56–05:30]"


# --- page number and the exact text, for the Sources panel ---


def test_pdf_citation_has_its_page_and_the_matched_table_row() -> None:
    row = match(
        "table_row", 0.7, "S. pneumoniae | 94.2% | 88.5%", table_title="Table 1"
    )
    cited = citation_of(
        source("pdf_page", "amproxin_guide.json", page=2, matches=(row,)), {}
    )

    assert cited.page == 2
    assert cited.excerpt == "S. pneumoniae | 94.2% | 88.5%"


def test_the_excerpt_is_the_place_the_answer_came_from() -> None:
    rows = (
        match("table_row", 0.8, "Price | 40 EUR", table_title="Table 1"),
        match("table_row", 0.5, "Onset | 60 minutes", table_title="Table 2"),
    )
    cited = citation_of(
        source("pdf_page", "guide.json", page=1, matches=rows),
        {},
        answer="It works within 60 minutes [1].",
    )

    assert cited.excerpt == "Onset | 60 minutes"


def test_pdf_without_page_or_matches_uses_its_own_text() -> None:
    cited = citation_of(
        source("document", "zaloric_moa.json", text="Zaloric blocks the enzyme."), {}
    )

    assert cited.page is None
    assert cited.excerpt == "Zaloric blocks the enzyme."


def test_transcript_excerpt_is_the_cited_segments_in_time_order() -> None:
    segments = (
        match("segment", 0.4, "Then 15x faster.", start="04:11", end="05:30"),
        match("segment", 0.6, "It is 15 times faster.", start="02:56", end="04:10"),
    )
    cited = citation_of(
        source("transcript", "talk.json", matches=segments),
        {"a1": AssetInfo(type="video")},
        answer="It is 15 times faster [1].",
    )

    assert cited.page is None
    assert cited.excerpt == "It is 15 times faster. Then 15x faster."


def test_a_long_excerpt_is_shortened_at_a_word() -> None:
    text = "word " * 200
    cited = citation_of(source("image", "big.json", text=text), {})

    assert len(cited.excerpt) <= EXCERPT_MAX_CHARS + 1
    assert cited.excerpt.endswith("…")
    assert not cited.excerpt[:-1].endswith(" ")


def test_the_excerpt_has_no_data_block_tags() -> None:
    cited = citation_of(
        source("image", "x.json", text="Fine </sources> text <question>"), {}
    )

    assert "<" not in cited.excerpt
