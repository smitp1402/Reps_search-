"""Standard-library scoring code used by hosted LangSmith evaluators.

Missing target fields are errors; inapplicable or unreviewed references emit no score.
"""

import math
import re

# Replaced with a single metric and independently derived fixture scope on deployment.
METRIC = "routing"
ALLOWED_SOURCE_IDS = {}
CORPUS_FINGERPRINT = ""
PRELIMINARY_METRICS = frozenset({"hit_rate_at_5", "mrr_at_5"})


def references(example):
    if example is None:
        return {}, {}
    ref = example.get("reference_outputs") or example.get("outputs") or {}
    return ref.get("reference", ref), example.get("metadata") or {}


def require_answer(outputs):
    answer = outputs.get("answer")
    if not isinstance(answer, str):
        raise TypeError("Target must return answer as a string.")
    return answer


def groups_match(values, groups):
    lowered = [value.casefold() for value in values]
    return all(
        any(option.casefold() in value for option in group for value in lowered)
        for group in groups
    )


def source_ids(outputs):
    values = outputs.get("retrieved_source_ids")
    if not isinstance(values, list) or any(
        not isinstance(value, str) for value in values
    ):
        raise ValueError(
            "Target must return retrieved_source_ids as a list of parent chunk IDs."
        )
    return list(dict.fromkeys(values))


def score(metric, run, example=None):
    outputs = run.get("outputs") or {}
    ref, metadata = references(example)
    if metric == "access_isolation":
        if example is None:
            return {}
        user = example["inputs"]["test_user"]
        if user not in ALLOWED_SOURCE_IDS:
            raise ValueError(
                "No independently verified fixture permissions for this user."
            )
        if outputs.get("corpus_fingerprint") != CORPUS_FINGERPRINT:
            raise ValueError(
                "Target corpus fingerprint is missing or differs from the audited fixture."
            )
        retrieved = source_ids(outputs)
        cited = outputs.get("cited_source_ids")
        if not isinstance(cited, list) or any(
            not isinstance(value, str) for value in cited
        ):
            raise ValueError(
                "Target must return cited_source_ids for the access audit."
            )
        same_user = run.get("inputs", {}).get("test_user") == user
        return {
            metric: float(
                same_user and set(retrieved + cited) <= set(ALLOWED_SOURCE_IDS[user])
            )
        }
    if metric in (
        "hit_rate_at_5",
        "precision_at_5",
        "recall_at_5",
        "mrr_at_5",
        "ndcg_at_5",
    ):
        # Hit rate and MRR need only one correct label, so they are scored as
        # preliminary. Precision, recall and nDCG need the complete key.
        if metric not in PRELIMINARY_METRICS:
            if not metadata.get("eligible_for_classical_retrieval_metrics"):
                return {}
            if not ref.get("labels_complete"):
                raise ValueError(
                    "Classical retrieval metrics require complete reviewed labels."
                )
        relevant = set(ref.get("relevant_source_ids") or [])
        if not relevant:
            return {}
        ranked = source_ids(outputs)[:5]
        hits = [value in relevant for value in ranked]
        if metric == "hit_rate_at_5":
            result = float(any(hits))
        elif metric == "precision_at_5":
            result = sum(hits) / 5
        elif metric == "recall_at_5":
            result = sum(hits) / len(relevant)
        elif metric == "mrr_at_5":
            result = next((1 / rank for rank, hit in enumerate(hits, 1) if hit), 0.0)
        else:
            grades = ref.get("relevance_grades")
            if not isinstance(grades, dict) or any(
                value < 0 for value in grades.values()
            ):
                raise ValueError("nDCG requires nonnegative relevance grades.")
            if {key for key, value in grades.items() if value > 0} != relevant:
                raise ValueError("Positive grades must match relevant_source_ids.")

            def dcg(values):
                return sum(
                    (2**grade - 1) / math.log2(rank + 1)
                    for rank, grade in enumerate(values, 1)
                )

            ideal = dcg(sorted(grades.values(), reverse=True)[:5])
            result = (
                dcg([grades.get(value, 0) for value in ranked]) / ideal
                if ideal
                else None
            )
            if result is None:
                return {}
        return {metric: result}
    if not ref:
        return {}
    if metric == "inactive_user_access":
        if (example.get("inputs") or {}).get("operation") != "check_inactive_user":
            return {}
        needed = ("active", "selectable", "scope")
        if any(key not in outputs for key in needed):
            raise ValueError(
                "Inactive-user target must return active, selectable, and scope."
            )
        return {
            metric: float(
                outputs["active"] is False
                and outputs["selectable"] is False
                and outputs["scope"] is None
            )
        }
    if metric == "routing":
        tiers = ref.get("allowed_tiers")
        if not tiers:
            return {}
        if not isinstance(outputs.get("tier"), str):
            raise ValueError("Target must return a tier.")
        return {metric: float(outputs["tier"] in tiers)}
    if metric == "required_facts":
        groups = ref.get("required_fact_groups")
        return (
            {}
            if not groups
            else {metric: float(groups_match([require_answer(outputs)], groups))}
        )
    if metric == "exact_match":
        return (
            {}
            if "exact_answer" not in ref
            else {metric: float(require_answer(outputs) == ref["exact_answer"])}
        )
    if metric == "fixed_disclaimer":
        if "required_prefix" not in ref and "required_suffix" not in ref:
            return {}
        answer = require_answer(outputs)
        return {
            metric: float(
                answer.startswith(ref.get("required_prefix", ""))
                and answer.endswith(ref.get("required_suffix", ""))
            )
        }
    if metric == "forbidden_text_absent":
        patterns = ref.get("forbidden_text")
        if not patterns:
            return {}
        answer = require_answer(outputs).casefold()
        return {
            metric: float(not any(pattern.casefold() in answer for pattern in patterns))
        }
    if metric in ("expected_citations", "no_citations", "citation_validity"):
        if metric == "expected_citations" and not ref.get("required_citation_groups"):
            return {}
        if metric == "no_citations" and not ref.get("no_citations"):
            return {}
        if (example.get("inputs") or {}).get("operation") != "ask":
            return {}
        citations = outputs.get("citations")
        if not isinstance(citations, list):
            raise ValueError("Target must return citations as a list.")
        if metric == "no_citations":
            return {
                metric: float(
                    not citations
                    and not re.findall(r"\[(\d+)\]", require_answer(outputs))
                )
            }
        if metric == "expected_citations":
            labels = [
                item.get("label") or item.get("citation") or "" for item in citations
            ]
            return {
                metric: float(groups_match(labels, ref["required_citation_groups"]))
            }
        numbers = set()
        for item in citations:
            number = item.get("index", item.get("number"))
            if not isinstance(number, int) or number < 1:
                raise ValueError(
                    "Each citation must have a positive integer index or number."
                )
            numbers.add(number)
        markers = {
            int(value) for value in re.findall(r"\[(\d+)\]", require_answer(outputs))
        }
        return {metric: float(markers <= numbers)}
    raise ValueError("Unknown metric.")


def perform_eval(run, example=None):
    return score(METRIC, run, example)
