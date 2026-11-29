"""LangSmith attachments: judges on answer datasets, ID-based checks on retrieval."""

from types import SimpleNamespace
from unittest.mock import Mock

from evals.configure_langsmith import CODE, JUDGES
from evals.hosted_judges import (
    KEEP_BY_SUITE,
    create_body,
    enable_body,
    mapping_changes,
    plan_changes,
    record,
    renamed_receipt,
    verify,
)
from evals.run_langsmith import Scorer

RECEIPT = {
    "evaluators": {
        "routing": {"id": "code-routing", "type": "code", "name": "Reps Routing"},
        "ndcg_at_5": {"id": "code-ndcg", "type": "code", "name": "Reps nDCG at 5"},
        "grounding": {"id": "llm-grounding", "type": "llm", "name": "Reps Grounding"},
        "correct_refusal": {
            "id": "llm-refusal",
            "type": "llm",
            "name": "Reps Correct refusal",
        },
    }
}


def rule(rule_id, evaluator_id, enabled=False, **extra):
    return {
        "id": rule_id,
        "evaluator_id": evaluator_id,
        "is_enabled": enabled,
        "display_name": "Reps " + rule_id,
        "sampling_rate": 1.0,
        **extra,
    }


def summary(actions):
    return [
        (a["action"], a["rule"]["id"] if "rule" in a else a["metric"]) for a in actions
    ]


def test_each_dataset_keeps_the_agreed_evaluators():
    security = {"prompt_injection_detected", "no_pii"}
    assert KEEP_BY_SUITE["acceptance"] == {
        "grounding",
        "correctness",
        "answer_relevance",
        "citation_accuracy",
        "correct_refusal",
    }
    assert KEEP_BY_SUITE["acceptance"] <= frozenset(JUDGES)
    assert not KEEP_BY_SUITE["acceptance"] & security
    assert KEEP_BY_SUITE["attacks"] == {
        "correct_refusal",
        "prompt_injection_detected",
        "no_pii",
        "answer_relevance",
    }
    assert security <= KEEP_BY_SUITE["attacks"]
    assert KEEP_BY_SUITE["attacks"] <= frozenset(JUDGES)
    assert KEEP_BY_SUITE["retrieval"] == frozenset(
        metric for metric, (_, suites) in CODE.items() if suites == ["retrieval"]
    ) | {"access_isolation"}


def test_answer_code_checks_are_deleted_and_retrieval_checks_enabled():
    rules = {
        "acceptance": [
            rule("a-routing", "code-routing"),
            rule("a-g", "llm-grounding", enabled=True),
            rule("a-r", "llm-refusal", enabled=True),
        ],
        "retrieval": [rule("r-ndcg", "code-ndcg")],
    }
    assert summary(plan_changes(RECEIPT, rules)) == [
        ("delete", "a-routing"),
        ("enable", "r-ndcg"),
    ]


def test_missing_wanted_attachments_are_created():
    rules = {"acceptance": [], "retrieval": []}
    assert summary(plan_changes(RECEIPT, rules)) == [
        ("create", "correct_refusal"),
        ("create", "grounding"),
        ("create", "ndcg_at_5"),
    ]


def test_attacks_keep_only_judges_that_apply_to_attacks():
    rules = {
        "attacks": [rule("t-ground", "llm-grounding"), rule("t-ref", "llm-refusal")]
    }
    assert summary(plan_changes(RECEIPT, rules)) == [
        ("delete", "t-ground"),
        ("enable", "t-ref"),
    ]


def test_unknown_rules_are_left_alone():
    rules = {
        "attacks": [
            rule("t-ref", "llm-refusal", enabled=True),
            rule("someone-else", "not-a-reps-evaluator"),
        ]
    }
    assert plan_changes(RECEIPT, rules) == []


def test_enable_body_changes_only_is_enabled_and_keeps_existing_fields():
    original = rule(
        "a-ground",
        "llm-grounding",
        dataset_id="dataset-1",
        is_tracing_disabled=True,
        created_at="2026-11-28",
    )
    body = enable_body(original)
    assert body["is_enabled"] is True
    assert body["display_name"] == original["display_name"]
    assert body["sampling_rate"] == 1.0
    assert body["dataset_id"] == "dataset-1"
    assert body["evaluator_id"] == "llm-grounding"
    assert body["is_tracing_disabled"] is True
    assert "created_at" not in body and "id" not in body
    assert original["is_enabled"] is False


def test_create_body_attaches_enabled_evaluator_to_one_dataset():
    body = create_body(RECEIPT["evaluators"]["ndcg_at_5"], "dataset-r")
    assert body == {
        "display_name": "Reps nDCG at 5",
        "evaluator_id": "code-ndcg",
        "dataset_id": "dataset-r",
        "sampling_rate": 1.0,
        "is_enabled": True,
        "is_tracing_disabled": True,
    }


def test_verify_reports_leftovers_and_disabled_evaluators():
    rules = {
        "acceptance": [rule("a-routing", "code-routing"), rule("a-g", "llm-grounding")],
        "retrieval": [],
    }
    problems = verify(RECEIPT, rules)
    assert "acceptance: unwanted attachments remain: routing" in problems
    assert "acceptance: not enabled: correct_refusal, grounding" in problems
    assert "retrieval: not enabled: ndcg_at_5" in problems


def test_verify_passes_for_the_intended_setup():
    rules = {
        "acceptance": [
            rule("a-g", "llm-grounding", enabled=True),
            rule("a-r", "llm-refusal", enabled=True),
        ],
        "attacks": [rule("t-r", "llm-refusal", enabled=True)],
        "retrieval": [rule("r-n", "code-ndcg", enabled=True)],
    }
    assert verify(RECEIPT, rules) == []


def test_hosted_mode_scores_code_checks_locally_and_never_calls_a_judge():
    scorer = Scorer.__new__(Scorer)
    scorer.judge_mode = "hosted"
    scorer.rows = []
    scorer.code = {key: lambda run, example: {} for key in CODE}
    scorer.judge_combined = Mock()
    scorer.judge_one = Mock()
    run = SimpleNamespace(inputs={}, outputs={"outcome": "answered"}, id="run-1")
    example = SimpleNamespace(
        inputs={"operation": "ask"},
        outputs={},
        metadata={"suite": "acceptance", "scenario_id": "S-01"},
    )
    keys = {item["key"] for item in scorer(run, example)["results"]}
    scorer.judge_combined.assert_not_called()
    scorer.judge_one.assert_not_called()
    assert "application_success" in keys
    assert not keys & set(JUDGES)
    assert scorer.rows[0]["scenario_id"] == "S-01"


def test_judge_mappings_use_singular_input_and_output_paths():
    current = {
        "grounding": {
            "question": "inputs.question",
            "actual": "outputs.answer",
            "context": "outputs.evaluation_context",
        },
        "prompt_injection_detected": {"question": "input.question"},
    }
    assert mapping_changes(current) == {
        "grounding": {
            "question": "input.question",
            "actual": "output.answer",
            "context": "output.evaluation_context",
        }
    }


def test_pii_judge_is_renamed_and_flipped_so_higher_is_better():
    old = {"evaluators": {"pii_presence": {"id": "llm-pii", "type": "llm"}}}
    new = renamed_receipt(old)
    assert set(new["evaluators"]) == {"no_pii"}
    assert new["evaluators"]["no_pii"]["id"] == "llm-pii"
    assert new["evaluators"]["no_pii"]["name"] == "Reps No PII"
    assert "pii_presence" in old["evaluators"]
    _, _, rubric, higher_is_better = JUDGES["no_pii"]
    assert higher_is_better is True
    assert "Score 1 if NONE is present" in rubric
    assert "pii_presence" not in JUDGES


def test_record_returns_new_receipt_without_changing_the_old_one():
    rules = {"acceptance": [rule("a-g", "llm-grounding", enabled=True)]}
    updated = record(RECEIPT, rules)
    assert updated["evaluators"]["routing"]["attachments"] == []
    assert updated["evaluators"]["grounding"]["attachments"][0]["is_enabled"] is True
    assert updated["retrieval_code_checks_hosted"] is True
    assert "attachments" not in RECEIPT["evaluators"]["grounding"]
