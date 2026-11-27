"""Cutting asset content into searchable pieces along the structure the files already have."""

import json
from pathlib import Path

import pytest

from loader.chunkers import (
    ContentError,
    chunk_asset_json,
    chunk_feedback,
    chunk_raw_pdf,
    split_oversized,
)
from loader.pieces import Piece

DATA = Path(__file__).resolve().parents[3] / "data"


def pieces_of(file_name: str, asset_id: str = "a1") -> list[Piece]:
    content = json.loads((DATA / "assets" / file_name).read_text(encoding="utf-8"))
    return chunk_asset_json(asset_id, file_name, content)


def of_kind(pieces: list[Piece], kind: str) -> list[Piece]:
    return [piece for piece in pieces if piece.kind == kind]


# --- PDF converted to JSON ---


def test_pdf_page_gives_one_page_piece_plus_rows_and_sections():
    pieces = [p for p in pieces_of("ballistic_absorption_data.json") if p.page == 1]

    assert len(of_kind(pieces, "pdf_page")) == 1
    assert len(of_kind(pieces, "table_row")) == 4
    assert len(of_kind(pieces, "section")) == 3


def test_page_piece_is_a_parent_and_holds_the_full_page_text():
    page = of_kind(pieces_of("ballistic_absorption_data.json"), "pdf_page")[2]

    assert page.level == "parent"
    assert page.parent_key is None
    assert (
        "50mm radius" in page.text
    )  # this fact is only in the page text, not in any section


def test_rows_and_sections_point_to_their_page():
    pieces = pieces_of("ballistic_absorption_data.json")
    page_one = next(p for p in of_kind(pieces, "pdf_page") if p.page == 1)

    children = [p for p in pieces if p.page == 1 and p.level == "child"]

    assert len(children) == 7
    assert {child.parent_key for child in children} == {page_one.key}


def test_table_row_text_carries_title_and_column_names():
    rows = of_kind(pieces_of("amproxin_guide.json"), "table_row")
    row = next(r for r in rows if "Streptococcus pneumoniae" in r.text)

    assert "94.2%" in row.text
    assert "Eradication Rate (Amproxin): 94.2%" in row.text
    assert row.table_title in row.text
    assert row.page == 1
    assert row.table_id


def test_page_piece_keeps_structured_tables_for_the_answer_writer():
    page = next(
        p
        for p in of_kind(pieces_of("gridmaster_blueprint.json"), "pdf_page")
        if p.page == 2
    )

    assert page.extra_text is not None
    assert "24.5" in page.extra_text and "21.8" in page.extra_text


def test_section_text_starts_with_its_heading():
    section = of_kind(pieces_of("ballistic_absorption_data.json"), "section")[0]

    assert section.text.startswith(section.heading)


# --- video and audio ---


def test_transcript_gives_one_parent_and_one_child_per_segment():
    pieces = pieces_of("kyb_user_sub_1.json")

    parents, segments = of_kind(pieces, "transcript"), of_kind(pieces, "segment")
    assert len(parents) == 1 and parents[0].level == "parent"
    assert len(segments) >= 2
    assert {segment.parent_key for segment in segments} == {parents[0].key}


def test_segment_keeps_its_time_range():
    segments = of_kind(pieces_of("kyb_user_sub_1.json"), "segment")
    cooling = next(s for s in segments if "32 percent" in s.text)

    assert (cooling.start, cooling.end) == ("00:26", "00:38")


def test_transcript_parent_uses_the_full_transcript_not_the_shorter_segments():
    pieces = pieces_of("spinal_bridge_case_study.json")

    parent_words = len(of_kind(pieces, "transcript")[0].text.split())
    segment_words = sum(len(s.text.split()) for s in of_kind(pieces, "segment"))
    assert parent_words > segment_words


def test_plain_list_of_segments_is_accepted():
    content = [
        {"start": "00:00", "end": "00:05", "text": "Hello there."},
        {"start": "00:05", "end": "00:09", "text": "Second part."},
    ]

    pieces = chunk_asset_json("a1", "clip.json", content)

    assert of_kind(pieces, "transcript")[0].text == "Hello there. Second part."
    assert len(of_kind(pieces, "segment")) == 2


# --- image, text, flashcards ---


def test_image_is_one_piece_with_alt_ocr_and_elements():
    pieces = pieces_of("plating_layering_schema.json")

    assert len(pieces) == 1
    assert pieces[0].kind == "image" and pieces[0].level == "parent"
    assert "STRIKE FACE (5mm HEXENON-X)" in pieces[0].text
    assert "Ceramic Matrix" in pieces[0].text
    assert "cross-section schematic" in pieces[0].text


def test_text_submission_is_one_piece():
    pieces = pieces_of("aet_user_sub_002.json")

    assert len(pieces) == 1
    assert pieces[0].kind == "text_submission"


def test_plain_string_is_accepted_as_text():
    pieces = chunk_asset_json("a1", "note.json", "Just a typed answer.")

    assert [p.text for p in pieces] == ["Just a typed answer."]


def test_flashcards_give_one_piece_per_card():
    pieces = chunk_asset_json("a1", "cards.json", ["Card one text.", "Card two text."])

    assert [p.kind for p in pieces] == ["flashcard", "flashcard"]
    assert pieces[0].key != pieces[1].key


def test_unknown_shape_is_a_clear_error():
    with pytest.raises(ContentError, match="shape"):
        chunk_asset_json("a1", "odd.json", {"something": "else"})


def test_empty_content_is_a_clear_error():
    with pytest.raises(ContentError):
        chunk_asset_json("a1", "empty.json", [])


# --- keys ---


def test_keys_are_unique_and_stable():
    first = pieces_of("ballistic_absorption_data.json")
    second = pieces_of("ballistic_absorption_data.json")

    keys = [p.key for p in first]
    assert len(keys) == len(set(keys))
    assert keys == [p.key for p in second]
    assert all(key.startswith("a1:") for key in keys)


# --- raw PDF (no JSON provided) ---


def test_raw_pdf_gives_page_children_and_a_whole_document_parent():
    pieces = chunk_raw_pdf(
        "a1", "zaloric_moa.json", DATA / "raw_assets" / "zaloric_moa.pdf"
    )

    documents, pages = of_kind(pieces, "document"), of_kind(pieces, "pdf_page")
    assert len(documents) == 1 and documents[0].level == "parent"
    assert [p.page for p in pages] == [1, 2]
    assert {p.parent_key for p in pages} == {documents[0].key}
    assert all(p.level == "child" for p in pages)


def test_raw_pdf_text_is_cleaned_of_broken_line_spacing():
    pages = of_kind(
        chunk_raw_pdf(
            "a1", "zaloric_moa.json", DATA / "raw_assets" / "zaloric_moa.pdf"
        ),
        "pdf_page",
    )

    assert "Veldra leverages its potent muscle-relaxant properties" in pages[0].text
    assert "\n" not in pages[0].text


def test_raw_pdf_document_parent_keeps_table_headers_and_later_rows_together():
    document = of_kind(
        chunk_raw_pdf(
            "a1", "zaloric_moa.json", DATA / "raw_assets" / "zaloric_moa.pdf"
        ),
        "document",
    )[0]

    assert "Zaloric (Veldra) Nuvia (Aetheris)" in document.text
    assert "High (50mg - 100mg)" in document.text
    assert (
        "Primary Target" in document.text
    )  # this row is on page 2, without headers there


def test_long_raw_pdf_has_no_document_parent_and_pages_are_parents():
    pieces = chunk_raw_pdf(
        "a1",
        "zaloric_moa.json",
        DATA / "raw_assets" / "zaloric_moa.pdf",
        max_document_chars=200,
    )

    assert of_kind(pieces, "document") == []
    assert all(
        p.level == "parent" and p.parent_key is None
        for p in of_kind(pieces, "pdf_page")
    )


# --- feedback ---


def test_feedback_piece_names_the_task_and_the_score():
    piece = chunk_feedback(
        "fb-1", rep_title="Drone Pitch", score=9, text="Excellent structure."
    )

    assert piece.kind == "feedback" and piece.level == "parent"
    assert (
        "Drone Pitch" in piece.text
        and "9/10" in piece.text
        and "Excellent structure." in piece.text
    )
    assert piece.key == "feedback:fb-1"


# --- size guard ---


def test_piece_within_the_limit_is_returned_unchanged():
    piece = Piece(
        key="a1:x",
        parent_key=None,
        level="parent",
        kind="text_submission",
        text="Short text.",
        file_name="x.json",
    )

    assert split_oversized(piece, max_chars=100) == [piece]


def test_oversized_piece_is_split_at_sentence_ends_without_losing_text():
    sentences = [f"Sentence number {n} is here." for n in range(1, 21)]
    piece = Piece(
        key="a1:x",
        parent_key="a1",
        level="child",
        kind="section",
        text=" ".join(sentences),
        file_name="x.json",
        page=3,
    )

    parts = split_oversized(piece, max_chars=120)

    assert len(parts) > 1
    assert all(len(part.text) <= 120 for part in parts)
    assert all(
        sentence in " ".join(part.text for part in parts) for sentence in sentences
    )
    assert len({part.key for part in parts}) == len(parts)
    assert all(
        part.parent_key == "a1" and part.page == 3 and part.kind == "section"
        for part in parts
    )
