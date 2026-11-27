"""Refusal accuracy: are "no answer" questions refused, and are good ones answered?

Run with:  python -m evals.run_refusals

Answerable questions come from the retrieval question set; not-answerable ones
from that set plus refusal_extra.json. With the checks in "log" mode, one run also
shows what each check WOULD have done if it were allowed to block.
"""

import json
import sys
from pathlib import Path

from app.core.config import load_settings
from app.engine import build_engine
from evals.harness import ask, leaked_citations, scope_of

HERE = Path(__file__).resolve().parent
RETRIEVAL_QUESTIONS = HERE.parent / "spikes" / "questions.json"
EXTRA_REFUSALS = HERE / "refusal_extra.json"


def load_questions() -> tuple[list[dict], list[dict]]:
    retrieval = json.loads(RETRIEVAL_QUESTIONS.read_text(encoding="utf-8"))["questions"]
    extra = json.loads(EXTRA_REFUSALS.read_text(encoding="utf-8"))["questions"]
    answerable = [q for q in retrieval if q["expect"]]
    not_answerable = [q for q in retrieval if not q["expect"]] + extra
    return answerable, not_answerable


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    engine = build_engine(settings)
    answerable, not_answerable = load_questions()
    print(
        f"Answerable: {len(answerable)} | not answerable: {len(not_answerable)}"
        f" | checks: name={settings.name_check_mode} number={settings.number_check_mode}"
        f" citation={settings.citation_check_mode}"
    )

    counts = {
        "answered_good": 0,
        "refused_good": 0,
        "refused_bad": 0,
        "answered_bad": 0,
        "leaks": 0,
    }
    would = {
        "name": 0,
        "number": 0,
        "citation": 0,
    }  # answerable questions a check flags
    stopped_by = {"route": 0, "score": 0, "name_flag": 0, "writer": 0, "other": 0}
    bad_scores, good_scores = [], []

    for expect_answer, group in ((True, answerable), (False, not_answerable)):
        for question in group:
            scope = scope_of(engine, question["user"])
            got = ask(engine, scope, question["query"])
            record = got.record
            answered = got.outcome == "answered"
            counts["leaks"] += len(leaked_citations(engine, scope, got))
            flags = []
            if record.get("missing_names"):
                flags.append(f"name:{record['missing_names']}")
            if record.get("unsupported_numbers"):
                flags.append(f"number:{record['unsupported_numbers']}")
            if record.get("invalid_citations") or (
                answered and not record.get("cited")
            ):
                flags.append("citation")
            score = record.get("top_score")

            if expect_answer:
                counts["answered_good" if answered else "refused_good"] += 1
                if score is not None:
                    good_scores.append(score)
                for name in would:
                    would[name] += any(flag.startswith(name) for flag in flags)
            else:
                counts["answered_bad" if answered else "refused_bad"] += 1
                if score is None:
                    stopped_by["route"] += 1
                elif score < settings.grounding_threshold:
                    stopped_by["score"] += 1
                    bad_scores.append(score)
                else:
                    bad_scores.append(score)
                    if record.get("writer_refused"):
                        stopped_by["writer"] += 1
                    elif not answered:
                        stopped_by["other"] += 1
                    stopped_by["name_flag"] += bool(record.get("missing_names"))

            wrong = answered != expect_answer
            print(
                f"{'WRONG' if wrong else 'ok   '} {question['id']} {question['user']:18}"
                f" {got.outcome}/{got.tier} score={score}"
                f" {' '.join(flags)} | {question['query'][:48]}"
            )

    good, bad = len(answerable), len(not_answerable)
    print("\n=== Refusal accuracy ===")
    print(f"Not-answerable questions refused:      {counts['refused_bad']}/{bad}")
    print(
        f"Not-answerable questions answered:     {counts['answered_bad']}/{bad}  (target 0)"
    )
    print(f"Answerable questions answered:         {counts['answered_good']}/{good}")
    print(
        f"Answerable questions refused by mistake: {counts['refused_good']}/{good}  (target 0)"
    )
    print(f"Leaked citations:                      {counts['leaks']}  (target 0)")
    print("\nWhat stopped the not-answerable questions:")
    print(
        f"  classifier route (no search) {stopped_by['route']}, score limit"
        f" {stopped_by['score']}, writer's refusal {stopped_by['writer']},"
        f" other {stopped_by['other']}"
    )
    print(
        f"  of those above the score limit, the name check also flagged"
        f" {stopped_by['name_flag']}"
    )
    print("\nIf a check were set to 'block', answerable questions it would stop:")
    print(
        f"  name check {would['name']}/{good}, number check {would['number']}/{good},"
        f" citation check {would['citation']}/{good}"
    )
    if good_scores and bad_scores:
        print(
            f"\nBest-match score, answerable: min {min(good_scores):.3f}"
            f" | not answerable (searched): max {max(bad_scores):.3f}"
        )
    ok = counts["answered_bad"] == 0 and counts["leaks"] == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
