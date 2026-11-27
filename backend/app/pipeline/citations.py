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


def _page_location(source: Source, answer: str) -> str:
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
    return location


def _time_range(source: Source, answer: str) -> str:
    """The time range to cite: every segment that shares a number with the answer.

    Two neighbouring segments can both hold the fact ("15 times faster", then
    "this 15x increase"), so the range runs from the first to the last of them.
    """
    best = _best(source, "segment", answer)
    if best is None:
        return "full recording"
    supporting = [
        match
        for match in source.matches
        if match.kind == "segment" and answer and _overlap(match.text, answer)[0] > 0
    ] or [best]
    start = min(match.start or "" for match in supporting)
    end = max(match.end or "" for match in supporting)
    return f"{start}–{end}"


def citation_of(
    source: Source, assets: Mapping[str, AssetInfo], answer: str = ""
) -> Citation:
    """The citation for a source. Pass the written answer to point at the exact place."""
    info = assets.get(source.asset_id or "", AssetInfo(type=""))
    stem = _stem(source.file_name)

    def made(label: str, file_name: str, location: str, kind: str) -> Citation:
        return Citation(
            label=f"[{label}]",
            file_name=file_name,
            location=location,
            kind=kind,
            asset_id=source.asset_id,
            has_file=info.has_file,
            has_thumbnail=info.has_thumbnail,
        )

    if source.kind in ("pdf_page", "document"):
        file_name = f"{stem}.pdf"
        location = _page_location(source, answer)
        return made(f"{file_name}: {location}", file_name, location, "pdf")
    if source.kind == "transcript":
        medium = "Audio" if info.type == "audio" else "Video"
        location = _time_range(source, answer)
        return made(f"{medium}: {stem}, {location}", stem, location, medium.lower())
    if source.kind == "image":
        return made(f"Image: {stem}", stem, "image", "image")
    if source.kind == "feedback":
        title = FEEDBACK_TITLE.match(source.text)
        name = title.group(1) if title else "your submission"
        return made(f"Coach feedback: {name}", "Coach feedback", name, "feedback")
    if source.kind == "text_submission":
        return made(f"Submission: {stem}", stem, "your written submission", "text")
    return made(stem or source.kind, stem or source.kind, source.kind, source.kind)
