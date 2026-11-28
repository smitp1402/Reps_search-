"""The query log: one line per question, with personal data masked."""

import json
import logging

from app.pipeline.query_log import mask_pii, write_query_log


def test_emails_are_masked() -> None:
    assert mask_pii("Mail jane.doe+x@acme-pharma.com now") == "Mail [email] now"


def test_phone_numbers_are_masked() -> None:
    assert mask_pii("Call +1 (415) 555-0132 or 0151 2345 6789.") == (
        "Call [phone] or [phone]."
    )


def test_ordinary_numbers_stay() -> None:
    text = "Eradication 94.2% vs 88.5%, dose 250mg, 2024-02-13, 15x faster, 00:26–00:38"

    assert mask_pii(text) == text


def test_the_log_line_holds_the_masked_question(caplog) -> None:
    with caplog.at_level("INFO", logger="query_log"):
        write_query_log({"query": "My email is a@b.co, what is PUE?", "tier": "x"})

    (record,) = [r for r in caplog.records if r.name == "query_log"]
    entry = json.loads(record.message)
    assert entry["query"] == "My email is [email], what is PUE?"
    assert "a@b.co" not in record.message


def test_a_long_question_is_masked_before_it_is_cut() -> None:
    question = "x" * 195 + " a@b.co"
    logger = logging.getLogger("query_log")
    records: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: records.append(record.getMessage())
    logger.addHandler(handler)
    logger.setLevel("INFO")
    try:
        write_query_log({"query": question})
    finally:
        logger.removeHandler(handler)

    assert "a@b" not in records[0]
