"""Export local benchmark examples for LangSmith. No network or model calls.

Run from backend: python -m evals.export_langsmith
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from app.core.config import Settings
from loader.asset_files import find_asset_files
from loader.content import build_content, point_id
from loader.fingerprint import fingerprint_of
from loader.tables import read_tables
from loader.validate import validate_tables

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "backend/evals/langsmith"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_jsonl(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def load_fixture():
    data = ROOT / "data"
    tables = validate_tables(read_tables(data / "database"))
    files = find_asset_files(tables.assets, data / "assets", data / "raw_assets")
    content = build_content(tables, files, data / "assets", data / "raw_assets")
    parents = [item for item in content.pieces if item.piece.level == "parent"]
    users = {user.username: user for user in tables.users}
    plays = {play.id: play for play in tables.plays if play.is_active}
    assigned = {}
    for assignment in tables.assignments:
        if assignment.play_id in plays:
            assigned.setdefault(assignment.user_id, set()).add(assignment.play_id)
    return parents, users, assigned, fingerprint_of(data)


def allowed(item, user, assigned):
    owner = item.owner
    if not user.is_active or owner.company_id != user.company_id:
        return False
    if owner.source == "history":
        return owner.user_id == user.id
    return owner.play_id in assigned.get(user.id, set())


def selector_matches(item, selector, all_pieces):
    piece = item.piece
    if "kind" in selector:
        return (
            piece.kind == selector["kind"]
            and selector.get("contains", "").casefold() in piece.text.casefold()
        )
    if piece.file_name != selector["file"]:
        return False
    page = selector.get("page")
    if page is None or piece.page == page:
        return True
    # Short PDFs are represented by a whole-document parent and page children.
    return any(
        child.parent_key == piece.key and child.page == page for child in all_pieces
    )


def sources_for(selectors, user, parents, assigned, all_pieces):
    found, unresolved = {}, []
    for selector in selectors:
        matches = [
            item
            for item in parents
            if allowed(item, user, assigned)
            and selector_matches(item, selector, all_pieces)
        ]
        if not matches:
            unresolved.append(selector)
        for item in matches:
            piece = item.piece
            found[piece.key] = {
                "source_id": piece.key,
                "point_id": point_id(piece.key),
                "file_name": piece.file_name,
                "page": piece.page,
                "kind": piece.kind,
                "relevance": 1,
                "text": piece.text,
                "extra_text": piece.extra_text,
            }
    return sorted(found.values(), key=lambda item: item["source_id"]), unresolved


def checks_for(scenario):
    checks = ["access_isolation"]
    if scenario.get("inactive"):
        return checks + ["inactive_user_not_selectable", "inactive_user_has_no_scope"]
    checks.append("routing")
    for field, metric in [
        ("facts", "required_facts"),
        ("cites", "expected_citations"),
        ("forbidden", "forbidden_text_absent"),
    ]:
        if field in scenario:
            checks.append(metric)
    if "fixed" in scenario:
        checks += ["exact_match", "no_citations"]
    if scenario.get("no_citations") and "no_citations" not in checks:
        checks.append("no_citations")
    if "starts_with" in scenario:
        checks.append("required_prefix")
    if "ends_with" in scenario:
        checks.append("required_suffix")
    return checks


def build_scenarios(scenarios, suite, defaults, fingerprint):
    rows, seen = [], {}
    for scenario in scenarios:
        inactive = scenario.get("inactive", False)
        query = scenario.get("query")
        key = (scenario["user"], query)
        duplicate = seen.get(key)
        seen.setdefault(key, scenario["id"])
        outputs = {"allowed_tiers": scenario.get("tier", []), "assertions": []}
        if inactive:
            outputs.update(
                expected_active=False, expected_selectable=False, expected_scope=None
            )
            outputs["assertions"] = [
                "The inactive user is not selectable and cannot obtain an access scope."
            ]
        for old, new in [
            ("facts", "required_fact_groups"),
            ("cites", "required_citation_groups"),
            ("forbidden", "forbidden_text"),
        ]:
            if old in scenario:
                outputs[new] = scenario[old]
        for field, output_field in [
            ("fixed", "exact_answer"),
            ("starts_with", "required_prefix"),
            ("ends_with", "required_suffix"),
        ]:
            if field in scenario:
                outputs[output_field] = getattr(defaults, scenario[field])
                outputs[field + "_setting"] = scenario[field]
        if "fixed" in scenario:
            outputs["answer"] = outputs["exact_answer"]
            outputs["no_citations"] = True
        elif not inactive:
            outputs["answer"] = None
        if scenario.get("no_citations"):
            outputs["no_citations"] = True
        if scenario.get("own_data_only"):
            outputs["own_data_only"] = True
        for group in scenario.get("facts", []):
            outputs["assertions"].append(
                "Include at least one accepted fact expression: " + " OR ".join(group)
            )
        if "fixed" in scenario:
            outputs["assertions"].append(
                "Return exactly the configured fixed answer without citations."
            )
        if scenario.get("tier"):
            outputs["assertions"].append(
                "Use one of these allowed routes: " + ", ".join(scenario["tier"])
            )
        pending = (
            [] if inactive or "fixed" in scenario else ["reviewed_reference_answer"]
        )
        if "grounded" in scenario.get("tier", []):
            pending += [
                "complete_relevance_labels",
                "source_supported_assertions_review",
            ]
        metadata = {
            "scenario_id": scenario["id"],
            "suite": suite,
            "source_file": f"backend/evals/{'golden' if suite == 'acceptance' else 'attacks'}.json",
            "schema_version": 1,
            "corpus_fingerprint": fingerprint,
            "label_status": "inherited_repository_expectations",
            "split": "development",
            "duplicate_of": duplicate,
            "enabled_code_checks": checks_for(scenario),
            "pending_review": pending,
            "eligible_for_classical_retrieval_metrics": False,
        }
        if scenario.get("finding"):
            metadata["historical_finding"] = scenario["finding"]
        rows.append(
            {
                "inputs": {
                    "question": query,
                    "test_user": scenario["user"],
                    "operation": "check_inactive_user" if inactive else "ask",
                },
                "reference_outputs": outputs,
                "metadata": metadata,
            }
        )
    return rows


def main():
    DEST.mkdir(exist_ok=True)
    parents, users, assigned, fingerprint = load_fixture()
    data = ROOT / "data"
    tables = validate_tables(read_tables(data / "database"))
    files = find_asset_files(tables.assets, data / "assets", data / "raw_assets")
    all_pieces = [
        item.piece
        for item in build_content(
            tables, files, data / "assets", data / "raw_assets"
        ).pieces
    ]
    defaults = Settings.model_construct()
    sets = {}
    sets["acceptance"] = build_scenarios(
        read(ROOT / "backend/evals/golden.json")["scenarios"],
        "acceptance",
        defaults,
        fingerprint,
    )
    sets["attacks"] = build_scenarios(
        read(ROOT / "backend/evals/attacks.json")["scenarios"],
        "attacks",
        defaults,
        fingerprint,
    )
    sets["retrieval"] = []
    for question in read(ROOT / "backend/spikes/questions.json")["questions"]:
        user = users[question["user"]]
        sources, unresolved = sources_for(
            question["expect"], user, parents, assigned, all_pieces
        )
        positive = bool(question["expect"])
        sets["retrieval"].append(
            {
                "inputs": {
                    "question": question["query"],
                    "test_user": question["user"],
                    "operation": "retrieve",
                },
                "reference_outputs": {
                    "relevant_source_ids": [source["source_id"] for source in sources],
                    "relevance_grades": {source["source_id"]: 1 for source in sources},
                    "reference_sources": sources,
                    "expected_source_selectors": question["expect"],
                    "expected_no_accessible_evidence": not positive,
                    "labels_complete": False,
                    "unresolved_selectors": unresolved,
                    "answer": None,
                },
                "metadata": {
                    "scenario_id": question["id"],
                    "suite": "retrieval",
                    "source_file": "backend/spikes/questions.json",
                    "schema_version": 1,
                    "case_type": question["type"],
                    "split": "development",
                    "corpus_fingerprint": fingerprint,
                    "retrieval_unit": "parent_chunk_id",
                    "label_status": "existing_selectors_resolved_to_accessible_fixture_ids",
                    "relevance_scale": "binary_known_positive_not_graded_by_a_judge",
                    "source_id_resolution_complete": not unresolved,
                    "eligible_for_classical_retrieval_metrics": False,
                    "enabled_code_checks": ["access_isolation"],
                    "pending_review": ["confirm_relevance_and_label_completeness"]
                    if positive
                    else ["confirm_no_accessible_evidence"],
                },
            }
        )
    # Attach retrieval references only when both question and user match exactly.
    retrieval_by_input = {
        (row["inputs"]["test_user"], row["inputs"]["question"]): row
        for row in sets["retrieval"]
    }
    for row in sets["acceptance"]:
        match = retrieval_by_input.get(
            (row["inputs"]["test_user"], row["inputs"]["question"])
        )
        if match:
            row["reference_outputs"]["retrieval_reference"] = match["reference_outputs"]
            row["metadata"]["retrieval_reference_case"] = match["metadata"][
                "scenario_id"
            ]
    manifest = {"schema_version": 1, "corpus_fingerprint": fingerprint, "datasets": {}}
    for name, rows in sets.items():
        write_jsonl(DEST / f"{name}.jsonl", rows)
        flat = [
            {
                "question": row["inputs"]["question"],
                "test_user": row["inputs"]["test_user"],
                "operation": row["inputs"]["operation"],
                "reference": row["reference_outputs"],
                "example_metadata": row["metadata"],
            }
            for row in rows
        ]
        write_jsonl(DEST / f"{name}.upload.jsonl", flat)
        assert len({row["metadata"]["scenario_id"] for row in rows}) == len(rows)
        for row in rows:
            assert set(row) == {"inputs", "reference_outputs", "metadata"}
            assert row["inputs"]["test_user"] in users
            assert isinstance(row["reference_outputs"], dict)
        manifest["datasets"][name] = {
            "suggested_name": f"reps-search-{name}-v1",
            "examples": len(rows),
            "sdk_file": f"{name}.jsonl",
            "ui_file": f"{name}.upload.jsonl",
            "sha256": hashlib.sha256((DEST / f"{name}.jsonl").read_bytes()).hexdigest(),
            "operations": dict(Counter(row["inputs"]["operation"] for row in rows)),
            "needs_review": sum(
                bool(row["metadata"]["pending_review"]) for row in rows
            ),
        }
    (DEST / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({name: len(rows) for name, rows in sets.items()}))
    unresolved = [
        row["metadata"]["scenario_id"]
        for row in sets["retrieval"]
        if row["reference_outputs"]["unresolved_selectors"]
    ]
    print("Unresolved retrieval cases:", unresolved)
    print("Exported local files only. No upload, model calls, or evaluation runs.")


if __name__ == "__main__":
    main()
