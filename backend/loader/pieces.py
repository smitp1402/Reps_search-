"""A searchable piece of content, before access labels are added."""

from dataclasses import dataclass
from typing import Literal

Level = Literal["parent", "child"]


@dataclass(frozen=True, slots=True)
class Piece:
    """One unit of content.

    A child is small and precise (a table row, a section, a timed segment) and points
    to its parent. A parent is the fuller text the answer writer reads (a page, a full
    transcript, a short document). Parents are searchable too.
    """

    key: str  # stable, readable id, unique across all pieces
    parent_key: str | None
    level: Level
    kind: str
    text: str  # the text that is embedded and searched
    file_name: str
    # Extra context for the answer writer only (for example a page's tables in structured form).
    extra_text: str | None = None
    # Where the piece is in its source, for citations.
    page: int | None = None
    table_id: str | None = None
    table_title: str | None = None
    heading: str | None = None
    start: str | None = None
    end: str | None = None
