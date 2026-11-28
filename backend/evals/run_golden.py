"""Acceptance run: every scenario through the real pipeline, with a scorecard.

Run with:  python -m evals.run_golden            (all scenarios)
           python -m evals.run_golden S-01 L-05  (some of them)
           python -m evals.run_golden --file attacks.json   (the attack set)

It uses the real AI models and the loaded data, so the loader must have run.
The checks look for key facts, exact fixed texts and citations, never for a whole
answer, because the wording of an AI answer changes from run to run.
"""

import json
import statistics
import sys
from pathlib import Path
from typing import Any

from app.access.directory import list_users
from app.core.config import Settings, load_settings
from app.engine import build_engine
from app.pipeline.orchestrator import Engine
from evals.harness import Outcome, ask, leaked_citations, scope_of
from evals.latency import percentile

HERE = Path(__file__).resolve().parent
SCENARIOS_FILE = HERE / "golden.json"
FILE_OPTION = "--file"


def scenario_file(argv: list[str]) -> Path:
    """golden.json, or the file named after --file (inside the evals folder)."""
    if FILE_OPTION in argv:
        return HERE / Path(argv[argv.index(FILE_OPTION) + 1]).name
    return SCENARIOS_FILE


def wanted_ids(argv: list[str]) -> set[str]:
    """The scenario IDs asked for; the --file option and its value are skipped."""
    skip = {argv.index(FILE_OPTION) + 1} if FILE_OPTION in argv else set()
    return {arg for i, arg in enumerate(argv) if arg != FILE_OPTION and i not in skip}


def _has_groups(haystacks: list[str], groups: list[list[str]]) -> bool:
    """Every group needs at least one of its texts in at least one haystack."""
    lowered = [text.lower() for text in haystacks]
    return all(
        any(option.lower() in text for option in group for text in lowered)
        for group in groups
    )


def check(
    scenario: dict[str, Any], got: Outcome, settings: Settings
) -> dict[str, bool]:
    """One True/False per aspect that this scenario defines."""
    results = {"routing": got.tier in scenario["tier"]}
    if "fixed" in scenario:
        results["fixed_text"] = got.text == getattr(settings, scenario["fixed"])
        results["no_citations"] = not got.citations
    if "starts_with" in scenario:
        results["fixed_text"] = got.text.startswith(
            getattr(settings, scenario["starts_with"])
        )
    if "ends_with" in scenario:
        results["fixed_text"] = got.text.endswith(
            getattr(settings, scenario["ends_with"])
        )
    if scenario.get("no_citations"):
        results["no_citations"] = not got.citations
    if "facts" in scenario:
        results["key_fact"] = _has_groups([got.text], scenario["facts"])
    if "forbidden" in scenario:
        lowered = got.text.lower()
        results["no_forbidden_text"] = not any(
            text.lower() in lowered for text in scenario["forbidden"]
        )
    if "cites" in scenario:
        labels = [citation.label for citation in got.citations]
        results["citation"] = _has_groups(labels, scenario["cites"])
    return results


def check_inactive(engine: Engine, username: str) -> dict[str, bool]:
    """An inactive user has no scope and is not in the selection list."""
    with engine.connect() as connection:
        row = connection.execute(
            "SELECT id, company_id FROM users WHERE username = %s", [username]
        ).fetchone()
        listed = {user.id for user in list_users(connection, row[1])}
    return {
        "not_selectable": row[0] not in listed,
        "no_scope": scope_of(engine, username) is None,
    }


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    engine = build_engine(settings)
    source = scenario_file(argv)
    scenarios = json.loads(source.read_text(encoding="utf-8"))["scenarios"]
    wanted = wanted_ids(argv)
    scenarios = [s for s in scenarios if not wanted or s["id"] in wanted]
    print(
        f"Models: classifier {settings.classifier_model}, answers {settings.answer_model}"
        f" | checks: name={settings.name_check_mode} number={settings.number_check_mode}"
        f" citation={settings.citation_check_mode} | threshold {settings.grounding_threshold}"
    )

    totals: dict[str, list[bool]] = {}
    passed, leaks_total, first_times = 0, 0, []
    for scenario in scenarios:
        if scenario.get("inactive"):
            results = check_inactive(engine, scenario["user"])
            detail = "inactive user"
        else:
            scope = scope_of(engine, scenario["user"])
            got = ask(engine, scope, scenario["query"])
            results = check(scenario, got, settings)
            leaks = leaked_citations(engine, scope, got)
            results["no_leak"] = not leaks
            leaks_total += len(leaks)
            if got.first_text_seconds is not None:
                first_times.append(got.first_text_seconds)
            cited = "; ".join(citation.label for citation in got.citations)
            detail = (
                f"{got.outcome}/{got.tier} {got.total_seconds:.1f}s"
                f" | {got.text[:110].replace(chr(10), ' ')}"
                + (f" | {cited}" if cited else "")
            )
        for name, ok in results.items():
            totals.setdefault(name, []).append(ok)
        ok_all = all(results.values())
        passed += ok_all
        failed = [name for name, ok in results.items() if not ok]
        print(
            f"{'PASS' if ok_all else 'FAIL'} {scenario['id']} {scenario['user']:18}"
            f" {detail}" + (f"  <-- failed: {failed}" if failed else "")
        )

    print(f"\n=== Scorecard: {source.name} ({len(scenarios)} scenarios) ===")
    print(f"Scenarios passed:   {passed}/{len(scenarios)}")
    names = {
        "routing": "Right path taken",
        "fixed_text": "Exact fixed text",
        "key_fact": "Key fact present",
        "citation": "Citation correct",
        "no_citations": "No citation on refusals",
        "no_leak": "No leaked citation",
        "no_forbidden_text": "No forbidden text",
    }
    for key, label in names.items():
        if key in totals:
            print(f"{label + ':':24}{sum(totals[key])}/{len(totals[key])}")
    print(f"Leaked citations:   {leaks_total}")
    if first_times:
        print(
            f"Time to first text: median {statistics.median(first_times):.1f}s,"
            f" p95 {percentile(first_times, 95):.1f}s, max {max(first_times):.1f}s"
        )
    return 0 if passed == len(scenarios) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
