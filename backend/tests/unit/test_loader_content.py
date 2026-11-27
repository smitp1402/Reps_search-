"""Every piece gets access labels from the validated tables. Wrong labels would be a data leak."""

from collections import Counter
from functools import cache
from pathlib import Path

from loader.asset_files import find_asset_files
from loader.content import ContentResult, build_content, payload_of, point_id
from loader.embed import FakeEmbedder
from loader.models import ParsedTables
from loader.tables import read_tables
from loader.validate import validate_tables

DATA = Path(__file__).resolve().parents[3] / "data"


@cache
def real() -> tuple[ParsedTables, ContentResult]:
    tables = validate_tables(read_tables(DATA / "database"))
    files = find_asset_files(tables.assets, DATA / "assets", DATA / "raw_assets")
    return tables, build_content(tables, files, DATA / "assets", DATA / "raw_assets")


def test_every_piece_has_a_company_and_a_unique_key():
    _, content = real()

    keys = [labeled.piece.key for labeled in content.pieces]
    assert len(keys) == len(set(keys))
    assert all(labeled.company_id for labeled in content.pieces)


def test_knowledge_pieces_belong_to_a_play_and_to_no_user():
    _, content = real()
    knowledge = [p for p in content.pieces if p.source == "knowledge"]

    assert knowledge
    assert all(p.play_id and p.rep_id for p in knowledge)
    assert all(p.user_id is None and p.submission_id is None for p in knowledge)


def test_history_pieces_belong_to_one_user_and_submission():
    _, content = real()
    history = [p for p in content.pieces if p.source == "history"]

    assert history
    assert all(p.user_id and p.submission_id for p in history)


def test_knowledge_piece_company_is_the_company_of_its_play():
    tables, content = real()
    company_of_play = {play.id: play.company_id for play in tables.plays}

    wrong = [
        p.piece.key
        for p in content.pieces
        if p.source == "knowledge" and company_of_play[p.play_id] != p.company_id
    ]

    assert wrong == []


def test_history_piece_company_and_user_match_the_submission():
    tables, content = real()
    submissions = {s.id: s for s in tables.submissions}

    wrong = [
        p.piece.key
        for p in content.pieces
        if p.source == "history"
        and (
            submissions[p.submission_id].user_id != p.user_id
            or submissions[p.submission_id].company_id != p.company_id
        )
    ]

    assert wrong == []


def test_content_of_a_rejected_submission_is_not_indexed():
    raw = read_tables(DATA / "database")
    rejected_asset = next(s.asset_id for s in raw.submissions if s.id == "sub-hex-005")
    _, content = real()

    assert (
        DATA / "assets" / "user_submission_005.json"
    ).is_file()  # the file exists, but must be ignored
    assert [p for p in content.pieces if p.asset_id == rejected_asset] == []
    assert any(skipped.asset_id == rejected_asset for skipped in content.skipped)


def test_each_kept_feedback_becomes_one_history_piece_for_the_right_user():
    tables, content = real()
    feedback_pieces = [p for p in content.pieces if p.piece.kind == "feedback"]
    user_of_submission = {s.id: s.user_id for s in tables.submissions}

    assert len(feedback_pieces) == 38
    assert all(
        user_of_submission[p.submission_id] == p.user_id for p in feedback_pieces
    )


def test_submission_without_transcript_still_has_its_feedback_piece():
    _, content = real()
    aaron = "a1b2-401"

    kinds = Counter(p.piece.kind for p in content.pieces if p.user_id == aaron)

    assert kinds == {"feedback": 1}


def test_the_two_pdfs_without_json_are_recovered_from_the_raw_files():
    _, content = real()

    assert set(content.recovered) == {"what_is_hexenon.json", "zaloric_moa.json"}
    assert any(
        "High (50mg - 100mg)" in p.piece.text
        for p in content.pieces
        if p.piece.file_name == "zaloric_moa.json"
    )


def test_assets_without_any_content_are_skipped_with_a_reason():
    _, content = real()
    reasons = Counter(skipped.reason for skipped in content.skipped)

    assert reasons["no content file"] == 8
    assert reasons["not used by any kept Rep or submission"] == 4


def test_daphne_history_holds_her_own_pitch_segment():
    _, content = real()
    daphne = "f2g3-580"

    segments = [
        p.piece
        for p in content.pieces
        if p.user_id == daphne and p.piece.kind == "segment"
    ]

    assert any("32 percent" in s.text and s.start == "00:26" for s in segments)


def test_piece_kinds_present():
    _, content = real()
    kinds = Counter(p.piece.kind for p in content.pieces)

    assert kinds["pdf_page"] >= 29 + 7
    assert kinds["image"] == 2
    assert kinds["document"] == 1
    assert {
        "table_row",
        "section",
        "transcript",
        "segment",
        "text_submission",
        "feedback",
    } <= set(kinds)


def test_payload_has_access_labels_location_and_no_empty_clutter():
    _, content = real()
    row = next(
        p
        for p in content.pieces
        if p.piece.kind == "table_row" and "94.2%" in p.piece.text
    )

    payload = payload_of(row, embedding_model="test-model")

    assert payload["source"] == "knowledge"
    assert payload["company_id"] == "comp-veldra-001"
    assert (
        payload["play_id"]
        and payload["chunk_id"] == row.piece.key
        and payload["parent_id"]
    )
    assert payload["page"] == 1 and payload["table_id"]
    assert payload["embedding_model"] == "test-model"
    assert "user_id" not in payload  # empty labels are left out
    assert payload["text"] == row.piece.text


def test_point_id_is_a_stable_uuid():
    assert point_id("a1:p1") == point_id("a1:p1")
    assert point_id("a1:p1") != point_id("a1:p2")
    assert len(point_id("a1:p1")) == 36


def test_fake_embedder_is_deterministic_unit_length_and_meaning_like():
    embedder = FakeEmbedder(dimensions=256)

    cooling, cooling_again, cake = embedder.embed(
        [
            "cooling energy cost savings",
            "cooling energy cost savings",
            "chocolate cake recipe",
        ]
    )
    similar = embedder.embed(["energy cost of cooling"])[0]

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b, strict=True))

    assert cooling == cooling_again
    assert len(cooling) == 256
    assert abs(dot(cooling, cooling) - 1.0) < 1e-9
    assert dot(cooling, similar) > dot(cooling, cake)
