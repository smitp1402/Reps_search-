"""One JSON line per question, for later analysis.

It records what happened (type, path, scores, check findings, time), not the
content of any source and never a secret. Emails and phone numbers that a user
types into a question are masked before the line is written.
"""

import json
import logging
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

query_logger = logging.getLogger("query_log")

MAX_QUERY_CHARS = 200

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A run of digits with spaces, dashes, dots or brackets between them.
PHONE_CANDIDATE = re.compile(r"(?<![\w.])\+?\d[\d\s().-]{7,}\d(?![\w%])")
# Fewer digits are dates, prices or table values, not phone numbers.
MIN_PHONE_DIGITS = 9


def _mask_phone(match: re.Match[str]) -> str:
    digits = sum(character.isdigit() for character in match.group())
    return "[phone]" if digits >= MIN_PHONE_DIGITS else match.group()


def mask_pii(text: str) -> str:
    """Replace emails and phone numbers with [email] and [phone]."""
    return PHONE_CANDIDATE.sub(_mask_phone, EMAIL.sub("[email]", text))


def write_query_log(record: Mapping[str, Any]) -> None:
    entry = {"time": datetime.now(UTC).isoformat(timespec="seconds"), **record}
    if isinstance(entry.get("query"), str):
        # Mask first: cutting first could leave half an email behind.
        entry["query"] = mask_pii(entry["query"])[:MAX_QUERY_CHARS]
    query_logger.info(json.dumps(entry, ensure_ascii=False, default=str))
