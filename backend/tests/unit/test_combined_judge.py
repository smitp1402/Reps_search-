"""Combined grading retains score columns while making exactly one logical request."""

import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from evals.combined_judge import combined_manifest, parse_response, prepare_request
from evals.configure_langsmith import JUDGES
from evals.regrade_langsmith import RecordedTarget
from evals.run_langsmith import Scorer


def reply():
    return {
        "comment": "Independent rubric results; missing evidence is unscored.",
        **{key: 0.75 for key in JUDGES},
    }


def test_combined_schema_preserves_every_individual_feedback_key():
    manifest = combined_manifest("test-model")
    prompt, schema = prepare_request(
        manifest,
        {"answer": "actual", "evaluation_context": {"retrieved_sources": []}},
        {"question": "question"},
        {"answer": None},
    )
    assert set(schema["required"]) == {"comment", *JUDGES}
    assert schema["additionalProperties"] is False
    assert "actual" in prompt and "null" in prompt
    assert all(
        schema["properties"][key]["type"] == ["number", "null"] for key in JUDGES
    )


def test_single_response_keeps_null_scores_without_fabricating_values():
    value = reply()
    value["correctness"] = None
    assert parse_response(json.dumps(value))["correctness"] is None


@pytest.mark.parametrize("bad", [True, -0.1, 1.1, "pass"])
def test_invalid_scores_are_rejected(bad):
    value = reply()
    value["grounding"] = bad
    with pytest.raises(ValueError):
        parse_response(json.dumps(value))


def test_missing_score_is_rejected():
    value = reply()
    del value["grounding"]
    with pytest.raises(ValueError):
        parse_response(json.dumps(value))


def test_combined_grading_calls_api_once_for_all_eleven_scores():
    scorer = Scorer.__new__(Scorer)
    create = Mock(return_value=SimpleNamespace(output_text=json.dumps(reply())))
    scorer.judge = SimpleNamespace(responses=SimpleNamespace(create=create))
    scorer.model = "test-model"
    scorer.receipt = {"evaluators": {key: {"id": key} for key in JUDGES}}
    scorer.combined_manifest = combined_manifest("test-model")
    scorer.combined_hash = "fixture-hash"
    scorer.judge_calls = 0
    scorer.state_lock = threading.Lock()
    scorer.judge_errors = []
    result = scorer.judge_combined(
        {"answer": "actual", "evaluation_context": {}}, {"question": "question"}, {}
    )
    create.assert_called_once()
    assert scorer.judge_calls == 1
    assert {item["key"] for item in result} == set(JUDGES)
    assert len(result) == 11


def test_batch_failure_leaves_every_ai_metric_unscored():
    scorer = Scorer.__new__(Scorer)
    scorer.judge = SimpleNamespace(
        responses=SimpleNamespace(create=Mock(side_effect=RuntimeError("Unavailable")))
    )
    scorer.model = "test-model"
    scorer.combined_manifest = combined_manifest("test-model")
    scorer.judge_calls = 0
    scorer.state_lock = threading.Lock()
    scorer.judge_errors = []
    result = scorer.judge_combined(
        {"answer": "actual", "evaluation_context": {}}, {"question": "question"}, {}
    )
    assert len(result) == 11
    assert all(item["score"] is None for item in result)
    assert scorer.judge_calls == 1


def test_replay_matches_exact_example_ids_even_for_duplicate_questions(monkeypatch):
    from evals import regrade_langsmith

    inputs = {"question": "same question"}

    def record(answer):
        return {
            "inputs": inputs,
            "outputs": {"answer": answer},
            "source_run_id": "source",
            "source_experiment_id": "original",
        }

    target = RecordedTarget(
        {"first": record("first answer"), "second": record("second answer")}
    )
    monkeypatch.setattr(
        regrade_langsmith,
        "get_current_run_tree",
        lambda: SimpleNamespace(reference_example_id="second"),
    )
    assert target(inputs)["answer"] == "second answer"
    with pytest.raises(ValueError):
        target({"question": "changed question"})


def test_missing_target_output_is_not_marked_successful():
    from evals.configure_langsmith import CODE

    scorer = Scorer.__new__(Scorer)
    scorer.rows = []
    scorer.code = {key: lambda run, example: {} for key in CODE}
    run = SimpleNamespace(inputs={}, outputs=None, id="failed-run")
    example = SimpleNamespace(
        inputs={"operation": "retrieve"},
        outputs={},
        metadata={"suite": "retrieval", "scenario_id": "fixture"},
    )
    result = scorer(run, example)
    assert result["results"][0] == {"key": "application_success", "score": 0}
