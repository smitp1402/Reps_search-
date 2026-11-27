"""Cut asset content into pieces along the structure the files already have.

No fixed chunk size: a page, a table row, a section, a timed segment or an image is
one piece each. Sections and segments in the provided files are shorter than the full
page text and full transcript, so the full text is always kept as the parent piece.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from loader.pieces import Piece

# A short raw PDF is also kept whole, so a table that continues on the next page stays
# together with its headers. About 1,500 tokens.
DEFAULT_MAX_DOCUMENT_CHARS = 6000

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
WHITESPACE = re.compile(r"\s+")


class ContentError(Exception):
    """An asset's content cannot be used. The message is the reason for the load report."""


def clean(text: object) -> str:
    return WHITESPACE.sub(" ", str(text or "")).strip()


# --- PDF converted to JSON: a list of pages ---


def table_as_text(table: Mapping[str, Any]) -> str:
    headers = [clean(header) for header in table.get("headers", [])]
    lines = [clean(table.get("title")), " | ".join(headers)]
    lines += [" | ".join(clean(cell) for cell in row) for row in table.get("rows", [])]
    return "\n".join(line for line in lines if line)


def row_as_text(title: str, headers: Sequence[str], row: Sequence[object]) -> str:
    cells = "; ".join(
        f"{clean(header)}: {clean(cell)}"
        for header, cell in zip(headers, row, strict=False)
    )
    return f"{title}. {cells}" if title else cells


def chunk_pdf_page(
    asset_id: str, file_name: str, page: Mapping[str, Any], position: int
) -> list[Piece]:
    number = int(page.get("page") or position)
    page_key = f"{asset_id}:p{number}"
    tables = page.get("tables") or []

    pieces = [
        Piece(
            key=page_key,
            parent_key=None,
            level="parent",
            kind="pdf_page",
            text=clean(page.get("text")),
            file_name=file_name,
            extra_text="\n\n".join(table_as_text(table) for table in tables) or None,
            page=number,
        )
    ]
    for index, section in enumerate(page.get("sections") or [], start=1):
        heading, content = clean(section.get("heading")), clean(section.get("content"))
        pieces.append(
            Piece(
                key=f"{page_key}:{section.get('id') or f's{index}'}",
                parent_key=page_key,
                level="child",
                kind="section",
                text=f"{heading}. {content}" if heading else content,
                file_name=file_name,
                page=number,
                heading=heading or None,
            )
        )
    for table_index, table in enumerate(tables, start=1):
        table_id = str(table.get("id") or f"t{table_index}")
        title = clean(table.get("title"))
        for row_index, row in enumerate(table.get("rows") or [], start=1):
            pieces.append(
                Piece(
                    key=f"{page_key}:{table_id}:r{row_index}",
                    parent_key=page_key,
                    level="child",
                    kind="table_row",
                    text=row_as_text(title, table.get("headers") or [], row),
                    file_name=file_name,
                    page=number,
                    table_id=table_id,
                    table_title=title or None,
                )
            )
    return [piece for piece in pieces if piece.text]


# --- video and audio ---


def chunk_transcript(
    asset_id: str,
    file_name: str,
    full_transcript: str,
    segments: Sequence[Mapping[str, Any]],
) -> list[Piece]:
    parent_key = f"{asset_id}:transcript"
    parent_text = clean(full_transcript) or " ".join(
        clean(s.get("text")) for s in segments
    )
    pieces = [
        Piece(
            key=parent_key,
            parent_key=None,
            level="parent",
            kind="transcript",
            text=parent_text,
            file_name=file_name,
        )
    ]
    for index, segment in enumerate(segments, start=1):
        pieces.append(
            Piece(
                key=f"{asset_id}:seg{index}",
                parent_key=parent_key,
                level="child",
                kind="segment",
                text=clean(segment.get("text")),
                file_name=file_name,
                start=clean(segment.get("start")) or None,
                end=clean(segment.get("end")) or None,
            )
        )
    return [piece for piece in pieces if piece.text]


# --- image, text, flashcards ---


def chunk_image(
    asset_id: str, file_name: str, content: Mapping[str, Any]
) -> list[Piece]:
    elements = [
        f"{clean(element.get('label'))}: {clean(element.get('description'))}"
        for element in content.get("visual_elements") or []
    ]
    tags = ", ".join(clean(tag) for tag in content.get("tags") or [])
    parts = [
        clean(content.get("alt_text")),
        f"Text in the image: {clean(content.get('ocr_text'))}"
        if content.get("ocr_text")
        else "",
        " ".join(elements),
        f"Tags: {tags}" if tags else "",
    ]
    text = " ".join(part for part in parts if part)
    return (
        [Piece(f"{asset_id}:image", None, "parent", "image", text, file_name)]
        if text
        else []
    )


def chunk_text(asset_id: str, file_name: str, text: object) -> list[Piece]:
    cleaned = clean(text)
    return (
        [
            Piece(
                f"{asset_id}:text",
                None,
                "parent",
                "text_submission",
                cleaned,
                file_name,
            )
        ]
        if cleaned
        else []
    )


def chunk_flashcards(
    asset_id: str, file_name: str, cards: Sequence[object]
) -> list[Piece]:
    return [
        Piece(
            f"{asset_id}:card{index}",
            None,
            "parent",
            "flashcard",
            clean(card),
            file_name,
        )
        for index, card in enumerate(cards, start=1)
        if clean(card)
    ]


def chunk_asset_json(asset_id: str, file_name: str, content: object) -> list[Piece]:
    """Pick the chunker by the shape of the content. Accepts the documented and the real shapes."""
    if isinstance(content, str):
        pieces = chunk_text(asset_id, file_name, content)
    elif isinstance(content, dict) and "full_text" in content:
        pieces = chunk_text(asset_id, file_name, content["full_text"])
    elif isinstance(content, dict) and (
        "segments" in content or "full_transcript" in content
    ):
        pieces = chunk_transcript(
            asset_id,
            file_name,
            content.get("full_transcript") or "",
            content.get("segments") or [],
        )
    elif isinstance(content, dict) and ("ocr_text" in content or "alt_text" in content):
        pieces = chunk_image(asset_id, file_name, content)
    elif (
        isinstance(content, list)
        and content
        and all(isinstance(item, str) for item in content)
    ):
        pieces = chunk_flashcards(asset_id, file_name, content)
    elif (
        isinstance(content, list)
        and content
        and all(isinstance(item, dict) for item in content)
    ):
        if all(
            "start" in item and "text" in item and "page" not in item
            for item in content
        ):
            pieces = chunk_transcript(asset_id, file_name, "", content)
        else:
            pieces = [
                piece
                for position, page in enumerate(content, start=1)
                for piece in chunk_pdf_page(asset_id, file_name, page, position)
            ]
    else:
        raise ContentError("unknown content shape")

    if not pieces:
        raise ContentError("no text content")
    return pieces


# --- raw PDF, for assets whose JSON file is missing ---


def chunk_raw_pdf(
    asset_id: str,
    file_name: str,
    pdf_path: Path,
    max_document_chars: int = DEFAULT_MAX_DOCUMENT_CHARS,
) -> list[Piece]:
    """Extract page text from a PDF. Search is by page; a short document is also kept whole."""
    try:
        page_texts = [clean(page.extract_text()) for page in PdfReader(pdf_path).pages]
    except (PyPdfError, OSError, ValueError, KeyError) as error:
        raise ContentError(f"PDF cannot be read ({type(error).__name__})") from None

    numbered = [
        (number, text) for number, text in enumerate(page_texts, start=1) if text
    ]
    if not numbered:
        raise ContentError("PDF has no extractable text")

    document_text = " ".join(text for _, text in numbered)
    keep_whole = len(document_text) <= max_document_chars
    document_key = f"{asset_id}:doc"

    pieces: list[Piece] = []
    if keep_whole:
        pieces.append(
            Piece(document_key, None, "parent", "document", document_text, file_name)
        )
    for number, text in numbered:
        pieces.append(
            Piece(
                key=f"{asset_id}:p{number}",
                parent_key=document_key if keep_whole else None,
                level="child" if keep_whole else "parent",
                kind="pdf_page",
                text=text,
                file_name=file_name,
                page=number,
            )
        )
    return pieces


# --- coach feedback ---


def chunk_feedback(feedback_id: str, rep_title: str, score: int, text: str) -> Piece:
    return Piece(
        key=f"feedback:{feedback_id}",
        parent_key=None,
        level="parent",
        kind="feedback",
        text=f'Coach feedback on "{clean(rep_title)}" (score {score}/10): {clean(text)}',
        file_name="",
    )


# --- size guard ---


def hard_cut(text: str, max_chars: int) -> list[str]:
    return [text[start : start + max_chars] for start in range(0, len(text), max_chars)]


def pack_sentences(sentences: Sequence[str], max_chars: int) -> list[str]:
    """Join sentences into parts no longer than max_chars; a new part repeats the last sentence."""
    parts: list[str] = []
    current: list[str] = []
    for sentence in sentences:
        candidate = " ".join([*current, sentence])
        if current and len(candidate) > max_chars:
            parts.append(" ".join(current))
            overlap = current[-1]
            current = (
                [overlap, sentence]
                if len(overlap) + 1 + len(sentence) <= max_chars
                else [sentence]
            )
        else:
            current = [*current, sentence]
    if current:
        parts.append(" ".join(current))
    return parts


def split_oversized(piece: Piece, max_chars: int) -> list[Piece]:
    """Return the piece unchanged if it fits; else split it at sentence ends with a small overlap."""
    if len(piece.text) <= max_chars:
        return [piece]
    sentences = [
        part
        for sentence in SENTENCE_END.split(piece.text)
        for part in hard_cut(sentence, max_chars)
    ]
    return [
        replace(piece, key=f"{piece.key}#{index}", text=text)
        for index, text in enumerate(pack_sentences(sentences, max_chars), start=1)
    ]
