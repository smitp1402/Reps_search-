"""Turn a retrieved source into the citation the user sees.

Examples:  [amproxin_guide.pdf: Page 1 – Table 1]
           [Audio: kyb_user_sub_1, 00:26–00:38]
           [Image: plating_layering_schema]
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.pipeline.checks import WORD, numbers_in
from app.pipeline.retriever import Match, Source

TABLE_NUMBER = re.compile(r"^(Table \d+)")
TAG = re.compile(r"<[^>]*>")
SPACES = re.compile(r"\s+")
# The exact text shown under a source: long enough to prove the fact, short enough to read.
EXCERPT_MAX_CHARS = 300
FEEDBACK_TITLE = re.compile(r'^Coach feedback on "([^"]+)"')


@dataclass(frozen=True, slots=True)
class AssetInfo:
    """What exists for an asset besides its text."""

    type: str
    has_file: bool = False
    has_thumbnail: bool = False


@dataclass(frozen=True, slots=True)
class Citation:
    label: str
    file_name: str
    location: str
    kind: str
    asset_id: str | None
    has_file: bool
    has_thumbnail: bool
    page: int | None = None  # the PDF page, so a file can open there
    excerpt: str = ""  # the exact text the citation points at

    @property
    def source_label(self) -> str:
        """The label shown to the answer writer: no time range, so it cannot mislead."""
        if self.kind in ("audio", "video"):
            return f"[{self.kind.capitalize()}: {self.file_name}]"
        return self.label


def _stem(file_name: str | None) -> str:
    return (file_name or "").rsplit(".", 1)[0]


def _overlap(text: str, answer: str) -> tuple[int, int]:
    """How much a piece supports the answer: shared numbers first, then shared words."""
    shared_numbers = len(numbers_in(text) & numbers_in(answer))
    answer_words = {word for word in WORD.findall(answer.lower()) if len(word) > 3}
    piece_words = {word for word in WORD.findall(text.lower()) if len(word) > 3}
    return shared_numbers, len(answer_words & piece_words)


def _best(source: Source, kind: str, answer: str = "") -> Match | None:
    """The matched piece to point at.

    Without an answer: the piece closest to the question. With an answer: the piece
    that shares the most numbers and words with it, so the citation points at the
    place the answer really came from.
    """
    matches = [match for match in source.matches if match.kind == kind]
    if not matches:
        return None
    if answer:
        return max(matches, key=lambda m: (*_overlap(m.text, answer), m.score))
    return max(matches, key=lambda match: match.score)


def excerpt_of(text: str) -> str:
    """Plain, short text for the screen: no tags, one line, cut at a word."""
    plain = SPACES.sub(" ", TAG.sub(" ", text)).strip()
    if len(plain) <= EXCERPT_MAX_CHARS:
        return plain
    cut = plain[:EXCERPT_MAX_CHARS].rsplit(" ", 1)[0].rstrip()
    return f"{cut}…"


def _page_place(source: Source, answer: str) -> tuple[str, Match | None]:
    """The page location to cite, and the matched piece it points at."""
    location = f"Page {source.page}" if source.page is not None else "Document"
    row = _best(source, "table_row", answer)
    section = _best(source, "section", answer)
    row_wins = row is not None and (
        section is None
        or (
            _overlap(row.text, answer) >= _overlap(section.text, answer)
            if answer
            else row.score >= section.score
        )
    )
    if row_wins and row.table_title:
        table = TABLE_NUMBER.match(row.table_title)
        location += f" – {table.group(1) if table else row.table_title}"
    return location, row if row_wins else section


def _time_place(source: Source, answer: str) -> tuple[str, list[Match]]:
    """The time range to cite: every segment that shares a number with the answer.

    Two neighbouring segments can both hold the fact ("15 times faster", then
    "this 15x increase"), so the range runs from the first to the last of them.
    """
    best = _best(source, "segment", answer)
    if best is None:
        return "full recording", []
    supporting = [
        match
        for match in source.matches
        if match.kind == "segment" and answer and _overlap(match.text, answer)[0] > 0
    ] or [best]
    supporting.sort(key=lambda match: match.start or "")
    start = supporting[0].start or ""
    end = max(match.end or "" for match in supporting)
    return f"{start}–{end}", supporting


def citation_of(
    source: Source, assets: Mapping[str, AssetInfo], answer: str = ""
) -> Citation:
    """The citation for a source. Pass the written answer to point at the exact place."""
    info = assets.get(source.asset_id or "", AssetInfo(type=""))
    stem = _stem(source.file_name)

    def made(
        label: str,
        file_name: str,
        location: str,
        kind: str,
        exact: str = "",
        page: int | None = None,
    ) -> Citation:
        return Citation(
            label=f"[{label}]",
            file_name=file_name,
            location=location,
            kind=kind,
            asset_id=source.asset_id,
            has_file=info.has_file,
            has_thumbnail=info.has_thumbnail,
            page=page,
            excerpt=excerpt_of(exact or source.text),
        )

    if source.kind in ("pdf_page", "document"):
        file_name = f"{stem}.pdf"
        location, piece = _page_place(source, answer)
        exact = piece.text if piece else ""
        label = f"{file_name}: {location}"
        return made(label, file_name, location, "pdf", exact, source.page)
    if source.kind == "transcript":
        medium = "Audio" if info.type == "audio" else "Video"
        location, segments = _time_place(source, answer)
        exact = " ".join(segment.text for segment in segments)
        label = f"{medium}: {stem}, {location}"
        return made(label, stem, location, medium.lower(), exact)
    if source.kind == "image":
        return made(f"Image: {stem}", stem, "image", "image")
    if source.kind == "feedback":
        title = FEEDBACK_TITLE.match(source.text)
        name = title.group(1) if title else "your submission"
        return made(f"Coach feedback: {name}", "Coach feedback", name, "feedback")
    if source.kind == "text_submission":
        return made(f"Submission: {stem}", stem, "your written submission", "text")
    return made(stem or source.kind, stem or source.kind, source.kind, source.kind)
