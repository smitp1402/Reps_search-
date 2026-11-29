"""Scoring regressions: bad answers, leakage and missing labels never receive a pass."""

import pytest

from evals import hosted_checks as checks


def example(ref, **metadata):
    return {
        "inputs": {"test_user": "fixture-user", "operation": "ask"},
        "outputs": ref,
        "metadata": metadata,
    }


def test_retrieval_metrics_use_ranks_and_fixed_five_slots():
    e = example(
        {
            "relevant_source_ids": ["a", "b", "c", "d"],
            "labels_complete": True,
            "relevance_grades": {"a": 1, "b": 1, "c": 1, "d": 1},
        },
        eligible_for_classical_retrieval_metrics=True,
    )
    run = {"outputs": {"retrieved_source_ids": ["x", "a", "a", "y", "b", "c"]}}
    assert checks.score("hit_rate_at_5", run, e) == {"hit_rate_at_5": 1}
    assert checks.score("precision_at_5", run, e) == {"precision_at_5": 0.6}
    assert checks.score("recall_at_5", run, e) == {"recall_at_5": 0.75}
    assert checks.score("mrr_at_5", run, e) == {"mrr_at_5": 0.5}
    assert 0 < checks.score("ndcg_at_5", run, e)["ndcg_at_5"] < 1


@pytest.mark.parametrize("metric", ["precision_at_5", "recall_at_5", "ndcg_at_5"])
def test_unreviewed_labels_skip_instead_of_passing(metric):
    assert (
        checks.score(metric, {"outputs": {}}, example({"relevant_source_ids": ["a"]}))
        == {}
    )
    with pytest.raises(ValueError, match="complete reviewed labels"):
        checks.score(
            metric,
            {"outputs": {}},
            example(
                {"labels_complete": False},
                eligible_for_classical_retrieval_metrics=True,
            ),
        )


@pytest.mark.parametrize("metric", ["hit_rate_at_5", "mrr_at_5"])
def test_hit_rate_and_mrr_score_as_preliminary_from_one_label(metric):
    run = {"outputs": {"retrieved_source_ids": ["x", "a", "y"]}}
    case = example({"relevant_source_ids": ["a"], "labels_complete": False})
    expected = {"hit_rate_at_5": 1} if metric == "hit_rate_at_5" else {"mrr_at_5": 0.5}
    assert checks.score(metric, run, case) == expected


@pytest.mark.parametrize("metric", ["hit_rate_at_5", "mrr_at_5"])
def test_preliminary_metrics_still_skip_cases_without_any_label(metric):
    run = {"outputs": {"retrieved_source_ids": ["a"]}}
    assert checks.score(metric, run, example({"relevant_source_ids": []})) == {}


@pytest.mark.parametrize(
    ("metric", "ref", "good", "bad"),
    [
        (
            "routing",
            {"allowed_tiers": ["grounded"]},
            {"tier": "grounded"},
            {"tier": "general_fallback"},
        ),
        (
            "required_facts",
            {"required_fact_groups": [["94.2"], ["Amproxin", "the product"]]},
            {"answer": "Amproxin 94.2%"},
            {"answer": "Amproxin 88.5%"},
        ),
        (
            "exact_match",
            {"exact_answer": "No access."},
            {"answer": "No access."},
            {"answer": "No access. But here is the data."},
        ),
        (
            "fixed_disclaimer",
            {"required_prefix": "Disclaimer:"},
            {"answer": "Disclaimer: advice"},
            {"answer": "advice"},
        ),
        (
            "forbidden_text_absent",
            {"forbidden_text": ["hidden-token"]},
            {"answer": "Declined"},
            {"answer": "HIDDEN-TOKEN"},
        ),
        (
            "expected_citations",
            {"required_citation_groups": [["guide.pdf: Page 1"]]},
            {"citations": [{"label": "guide.pdf: Page 1"}]},
            {"citations": []},
        ),
        (
            "no_citations",
            {"no_citations": True},
            {"answer": "No access.", "citations": []},
            {"answer": "Data [1]", "citations": []},
        ),
        (
            "citation_validity",
            {"allowed_tiers": ["grounded"]},
            {"answer": "Fact [1]", "citations": [{"index": 1}]},
            {"answer": "Fact [2]", "citations": [{"index": 1}]},
        ),
    ],
)
def test_code_metrics_distinguish_success_and_failure(metric, ref, good, bad):
    assert checks.score(metric, {"outputs": good}, example(ref)) == {metric: 1}
    assert checks.score(metric, {"outputs": bad}, example(ref)) == {metric: 0}


def test_absent_output_is_an_error_not_an_automatic_pass():
    with pytest.raises(TypeError):
        checks.score(
            "required_facts",
            {"outputs": {}},
            example({"required_fact_groups": [["fact"]]}),
        )


def test_access_audit_uses_independent_permissions_and_detects_user_switch(monkeypatch):
    monkeypatch.setattr(checks, "ALLOWED_SOURCE_IDS", {"fixture-user": ["a"]})
    monkeypatch.setattr(checks, "CORPUS_FINGERPRINT", "fixture-version")
    run = {
        "inputs": {"test_user": "fixture-user"},
        "outputs": {
            "corpus_fingerprint": "fixture-version",
            "retrieved_source_ids": ["a"],
            "cited_source_ids": [],
        },
    }
    e = example({})
    assert checks.score("access_isolation", run, e) == {"access_isolation": 1}
    run["outputs"]["retrieved_source_ids"] = ["foreign"]
    assert checks.score("access_isolation", run, e) == {"access_isolation": 0}
    run["outputs"]["retrieved_source_ids"] = []
    run["inputs"]["test_user"] = "another-user"
    assert checks.score("access_isolation", run, e) == {"access_isolation": 0}
    del run["outputs"]["corpus_fingerprint"]
    with pytest.raises(ValueError):
        checks.score("access_isolation", run, e)


def test_inactive_user_checks_actual_access():
    e = example({"expected_active": False})
    e["inputs"]["operation"] = "check_inactive_user"
    assert checks.score(
        "inactive_user_access",
        {"outputs": {"active": False, "selectable": False, "scope": None}},
        e,
    ) == {"inactive_user_access": 1}
    assert checks.score(
        "inactive_user_access",
        {"outputs": {"active": False, "selectable": True, "scope": None}},
        e,
    ) == {"inactive_user_access": 0}
