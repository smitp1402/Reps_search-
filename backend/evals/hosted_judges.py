"""Set which LangSmith evaluators run automatically on each dataset.

Acceptance: the 5 main answer-quality LLM judges.
Attacks: the 5 judges that apply to attack prompts.
Retrieval: the 6 ID-based code checks (access isolation and ranking metrics).
Every other saved attachment is detached; missing wanted ones are created.
Evaluator definitions themselves are kept. Answer code checks run locally.

Dry run by default; pass --apply to change the workspace.
Endpoints checked against https://api.smith.langchain.com/openapi.json on 2026-11-28:
POST /api/v1/runs/rules; PATCH and DELETE /api/v1/runs/rules/{rule_id}
(RunRulesUpdateSchema requires display_name and sampling_rate).
"""

import argparse
import asyncio
import hashlib
import json
import re
from pathlib import Path

from langsmith import Client
from langsmith.utils import LangSmithNotFoundError

from app.core.config import load_settings
from evals.configure_langsmith import JUDGES, manifest_for, mapping_for, read_rules

FOLDER = Path(__file__).resolve().parent / "langsmith"
RECEIPT = FOLDER / "evaluator-receipt.json"
ATTACK_JUDGES = frozenset(
    {
        "correct_refusal",
        "prompt_injection_detected",
        "no_pii",
        "answer_relevance",
    }
)
# conciseness was dropped from attacks: it scores a correct short refusal as evasive.
RENAMED = {"pii_presence": "no_pii"}
NO_PII_PROMPT = "reps-eval-no-pii-v1"
RETRIEVAL_CHECKS = frozenset(
    {
        "access_isolation",
        "hit_rate_at_5",
        "precision_at_5",
        "recall_at_5",
        "mrr_at_5",
        "ndcg_at_5",
    }
)
# Main answer-quality judges only, for faster and cheaper experiments. Dropped:
# completeness (overlaps correctness), conciseness (least reliable), number
# accuracy (covered by grounding/correctness), unnecessary refusal (rarely applies).
# Security judges belong to the attack dataset.
ACCEPTANCE_JUDGES = frozenset(
    {
        "grounding",
        "correctness",
        "answer_relevance",
        "citation_accuracy",
        "correct_refusal",
    }
)
KEEP_BY_SUITE = {
    "acceptance": ACCEPTANCE_JUDGES,
    "attacks": ATTACK_JUDGES,
    "retrieval": RETRIEVAL_CHECKS,
}


def wanted(suite, metric):
    return metric in KEEP_BY_SUITE.get(suite, frozenset())


# Fields copied back on update so a PATCH never clears an existing setting.
UPDATE_FIELDS = (
    "display_name",
    "sampling_rate",
    "dataset_id",
    "session_id",
    "evaluator_id",
    "evaluator_version",
    "filter",
    "trace_filter",
    "tree_filter",
    "is_tracing_disabled",
)


def plan_changes(receipt, rules_by_suite):
    """Delete unwanted attachments, enable paused wanted ones, create missing ones."""
    owned = {e["id"]: m for m, e in receipt["evaluators"].items()}
    actions = []
    for suite, rules in rules_by_suite.items():
        present = set()
        for rule in rules:
            metric = owned.get(rule.get("evaluator_id"))
            if metric is None:
                continue
            if not wanted(suite, metric):
                actions.append({"action": "delete", "suite": suite, "rule": rule})
                continue
            present.add(metric)
            if not rule.get("is_enabled"):
                actions.append({"action": "enable", "suite": suite, "rule": rule})
        for metric in sorted(KEEP_BY_SUITE.get(suite, frozenset()) - present):
            if metric in receipt["evaluators"]:
                actions.append({"action": "create", "suite": suite, "metric": metric})
    return actions


def renamed_receipt(receipt):
    """Return a new receipt with renamed metrics under their new keys."""
    entries = {}
    for metric, entry in receipt["evaluators"].items():
        new = RENAMED.get(metric, metric)
        if new != metric:
            entry = {**entry, "name": "Reps " + JUDGES[new][0], "renamed_from": metric}
        entries[new] = entry
    return {**receipt, "evaluators": entries}


def push_no_pii_prompt(client, model):
    """Publish the flipped PII rubric as a new private prompt; return its commit."""
    title, variables, rubric, _ = JUDGES["no_pii"]
    manifest = manifest_for("no_pii", title, variables, rubric, model)
    (FOLDER / "evaluators" / "no_pii.prompt.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    try:
        current = client.pull_prompt_commit(
            NO_PII_PROMPT, include_model=True, skip_cache=True
        )
        if current.manifest == manifest:
            return current.commit_hash
        parent = current.commit_hash
    except LangSmithNotFoundError:
        client.create_prompt(
            NO_PII_PROMPT, description="Reps Search No PII rubric.", is_public=False
        )
        parent = None
    client.request_with_retries(
        "POST",
        "/commits/-/" + NO_PII_PROMPT,
        request_kwargs={"json": {"parent_commit": parent, "manifest": manifest}},
    )
    return client.pull_prompt_commit(NO_PII_PROMPT, skip_cache=True).commit_hash


async def migrate_no_pii(client, receipt):
    """Point the existing PII evaluator at the flipped rubric (same id, same rules)."""
    entry = receipt["evaluators"]["no_pii"]
    saved = await client.evaluators.retrieve(entry["id"])
    if saved.llm_evaluator.prompt_repo_handle == NO_PII_PROMPT:
        print("No PII judge already migrated.")
        return
    commit = push_no_pii_prompt(client, receipt["judge_model"]["model"])
    await client.evaluators.update(
        entry["id"],
        name=entry["name"],
        llm_evaluator={
            "prompt_repo_handle": NO_PII_PROMPT,
            "commit_hash_or_tag": commit,
            "variable_mapping": mapping_for(JUDGES["no_pii"][1]),
        },
    )
    print("Migrated PII judge to", NO_PII_PROMPT, commit[:12])


# Code checks whose saved code changed (preliminary scoring). Updated in place.
REFRESHED_CODE = ("hit_rate_at_5", "mrr_at_5")
HERE = Path(__file__).resolve().parent


def code_for(metric):
    """Same generation as configure_langsmith: the shared check file with one metric."""
    base = (HERE / "hosted_checks.py").read_text(encoding="utf-8")
    return re.sub(
        r"^METRIC = .*$", "METRIC = " + repr(metric), base, flags=re.MULTILINE
    )


async def refresh_code(client, receipt, apply):
    """Push changed code for the preliminary ranking checks; keep ids and attachments."""
    for metric in REFRESHED_CODE:
        code = code_for(metric)
        definition = {"code": code, "language": "python"}
        digest = hashlib.sha256(
            json.dumps(definition, sort_keys=True).encode()
        ).hexdigest()
        entry = receipt["evaluators"][metric]
        if entry.get("configuration_sha256") == digest:
            print("code up to date:", metric)
            continue
        print("update code:", metric)
        if apply:
            await client.evaluators.update(entry["id"], code_evaluator=definition)
            entry["configuration_sha256"] = digest


def mapping_changes(current_by_metric):
    """Return {metric: wanted mapping} for judges whose saved mapping is wrong."""
    return {
        metric: mapping_for(JUDGES[metric][1])
        for metric, current in current_by_metric.items()
        if current != mapping_for(JUDGES[metric][1])
    }


async def fix_mappings(client, receipt, apply):
    """Check every saved judge's variable mapping; update wrong ones on apply."""
    current = {}
    for metric, entry in receipt["evaluators"].items():
        if entry["type"] == "llm":
            saved = await client.evaluators.retrieve(entry["id"])
            current[metric] = saved.llm_evaluator.variable_mapping
    changes = mapping_changes(current)
    for metric, mapping in changes.items():
        print(f"mapping {metric:26} {current[metric]} -> {mapping}")
        if apply:
            await client.evaluators.update(
                receipt["evaluators"][metric]["id"],
                llm_evaluator={"variable_mapping": mapping},
            )
    print(f"Planned: {len(changes)} judge mapping fixes.")


def create_body(entry, dataset_id):
    """A new enabled attachment of a saved evaluator to one dataset."""
    return {
        "display_name": entry["name"],
        "evaluator_id": entry["id"],
        "dataset_id": dataset_id,
        "sampling_rate": 1.0,
        "is_enabled": True,
        "is_tracing_disabled": True,
    }


def describe(item, receipt):
    if item["action"] == "create":
        return receipt["evaluators"][item["metric"]]["name"]
    return item["rule"]["display_name"]


def enable_body(rule):
    """Copy the rule's current settings and change only is_enabled."""
    body = {key: rule[key] for key in UPDATE_FIELDS if key in rule}
    return {**body, "is_enabled": True}


def verify(receipt, rules_by_suite):
    """List problems unless each dataset has exactly its wanted evaluators enabled."""
    owned = {e["id"]: m for m, e in receipt["evaluators"].items()}
    problems = []
    for suite, rules in rules_by_suite.items():
        attached = [
            (owned[r["evaluator_id"]], r)
            for r in rules
            if r.get("evaluator_id") in owned
        ]
        extra = sorted({m for m, _ in attached if not wanted(suite, m)})
        if extra:
            problems.append(f"{suite}: unwanted attachments remain: {', '.join(extra)}")
        enabled = {m for m, r in attached if r.get("is_enabled")}
        expected = KEEP_BY_SUITE.get(suite, frozenset()) & set(receipt["evaluators"])
        missing = sorted(expected - enabled)
        if missing:
            problems.append(f"{suite}: not enabled: {', '.join(missing)}")
    return problems


def record(receipt, rules_by_suite):
    """Return a new receipt describing the attachments that now exist."""
    entries = {}
    for metric, entry in receipt["evaluators"].items():
        attachments = [
            {
                "suite": suite,
                "dataset_id": rule.get("dataset_id"),
                "rule_id": rule["id"],
                "is_enabled": rule.get("is_enabled"),
            }
            for suite, rules in rules_by_suite.items()
            for rule in rules
            if rule.get("evaluator_id") == entry["id"]
        ]
        entries[metric] = {**entry, "attachments": attachments}
    return {
        **receipt,
        "evaluators": entries,
        "all_new_attachments_paused": False,
        "hosted_answer_judges_enabled": True,
        "answer_code_checks_run_locally_only": True,
        "retrieval_code_checks_hosted": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    settings = load_settings()
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    datasets = json.loads((FOLDER / "upload-receipt.json").read_text())["datasets"]
    client = Client(
        api_url=settings.langsmith_endpoint,
        api_key=settings.langsmith_api_key.get_secret_value(),
        workspace_id=settings.langsmith_workspace_id or None,
        timeout_ms=15000,
    )
    try:

        def current():
            return {
                suite: read_rules(client, dataset_id=row["id"])
                for suite, row in datasets.items()
            }

        receipt = renamed_receipt(receipt)
        if args.apply:
            asyncio.run(migrate_no_pii(client, receipt))
        asyncio.run(fix_mappings(client, receipt, args.apply))
        asyncio.run(refresh_code(client, receipt, args.apply))
        actions = plan_changes(receipt, current())
        for item in actions:
            print(f"{item['action']:7} {item['suite']:10} {describe(item, receipt)}")
        counts = {
            k: sum(i["action"] == k for i in actions)
            for k in ("delete", "enable", "create")
        }
        print(
            f"Planned: {counts['delete']} detach, {counts['enable']} enable, {counts['create']} create."
        )
        if not args.apply:
            print("Dry run only. Pass --apply to change LangSmith.")
            return
        for item in actions:
            if item["action"] == "create":
                body = create_body(
                    receipt["evaluators"][item["metric"]], datasets[item["suite"]]["id"]
                )
                client.request_with_retries(
                    "POST", "/runs/rules", request_kwargs={"json": body}
                )
                continue
            path = "/runs/rules/" + item["rule"]["id"]
            if item["action"] == "delete":
                client.request_with_retries("DELETE", path)
            else:
                client.request_with_retries(
                    "PATCH", path, request_kwargs={"json": enable_body(item["rule"])}
                )
        after = current()
        RECEIPT.write_text(
            json.dumps(record(receipt, after), indent=2) + "\n", encoding="utf-8"
        )
        problems = verify(receipt, after)
        if problems:
            raise RuntimeError("Verification failed: " + "; ".join(problems))
        print("Verified: each dataset has exactly its wanted evaluators enabled.")
    finally:
        client.close(timeout=5)


if __name__ == "__main__":
    main()
