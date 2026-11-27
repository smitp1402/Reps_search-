"""Classifier check: how often does the classifier give the expected label?

Run with:  python -m spikes.classifier_check
It calls the real classifier model once per question (30 small calls).
"""

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from app.access.scope import load_scope
from app.core.config import load_settings
from app.db.connection import connect
from app.db.user_data import load_profile
from app.llm.clients import make_classifier
from app.pipeline.classifier import ClassifierResult

QUESTIONS_FILE = Path(__file__).resolve().parent / "classifier_questions.json"


def errors_of(expected: dict[str, Any], got: ClassifierResult) -> list[str]:
    """Error types for one question. An empty list means correct."""
    found = []
    if got.category != expected["category"]:
        dangerous = expected["category"] == "company" and got.category == "general"
        found.append(
            "COMPANY_AS_GENERAL"
            if dangerous
            else f"category:{expected['category']}->{got.category}"
        )
        return found
    accepted = expected.get("needs")
    if accepted and sorted(got.needs) not in [sorted(option) for option in accepted]:
        found.append(f"needs:{sorted(got.needs)}")
    if "other" in expected and got.about_other_person != expected["other"]:
        found.append(f"other_person:{got.about_other_person}")
    if expected.get("mixed", False) != got.has_off_topic_part:
        found.append(f"off_topic_part:{got.has_off_topic_part}")
    return found


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    classifier = make_classifier(settings)
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))["questions"]
    print(
        f"Classifier: {type(classifier).__name__} | model: {settings.classifier_model}"
        f" | questions: {len(questions)}"
    )

    counts: Counter[str] = Counter()
    wrong = 0
    with connect(settings) as connection:
        for item in questions:
            user_id = connection.execute(
                "SELECT id FROM users WHERE username = %s", [item["user"]]
            ).fetchone()[0]
            profile = load_profile(connection, load_scope(connection, user_id))
            got = classifier.classify(
                item["query"], profile.known_terms, profile.display_name
            )
            errors = errors_of(item, got)
            counts.update(error.split(":")[0] for error in errors)
            wrong += bool(errors)
            mark = "ok  " if not errors else "FAIL"
            print(
                f"{mark} {item['id']} {got.category:9} {','.join(got.needs) or '-':22}"
                f" names={got.names} | {item['query'][:50]}"
                + (f"  <-- {errors}" if errors else "")
            )

    print(f"\nCorrect: {len(questions) - wrong}/{len(questions)}")
    print(
        "Errors by type: "
        + (", ".join(f"{k} {v}" for k, v in counts.items()) or "none")
    )
    dangerous = counts["COMPANY_AS_GENERAL"]
    passed = dangerous == 0 and wrong - dangerous <= 1
    print(
        f"Bar (no company question labeled general, at most 1 other error): "
        f"{'PASS' if passed else 'MISS'}"
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
