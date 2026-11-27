"""One JSON line per question, for later analysis.

It records what happened (type, path, scores, check findings, time), not the
content of any source and never a secret.
"""

import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

query_logger = logging.getLogger("query_log")

MAX_QUERY_CHARS = 200


def write_query_log(record: Mapping[str, Any]) -> None:
    entry = {"time": datetime.now(UTC).isoformat(timespec="seconds"), **record}
    if isinstance(entry.get("query"), str):
        entry["query"] = entry["query"][:MAX_QUERY_CHARS]
    query_logger.info(json.dumps(entry, ensure_ascii=False, default=str))
