"""Standard-library scoring code used by hosted LangSmith evaluators.

Missing target fields are errors; inapplicable or unreviewed references emit no score.
"""

import math
import re

# Replaced with a single metric and independently derived fixture scope on deployment.
METRIC = "access_isolation"
ALLOWED_SOURCE_IDS = {
    "aaron-veldra": [
        "ast-vel-001:p1",
        "ast-vel-001:p2",
        "ast-vel-002:p1",
        "ast-vel-002:p2",
        "feedback:fb-vel-002",
    ],
    "abigail-veldra": ["ast-vel-003:doc"],
    "adam-veldra": [],
    "alice-veldra": [],
    "amy-kyberon": [],
    "anika-veldra": [],
    "arthur-aetheris": [],
    "arthur-kyberon": [],
    "arthur-sentivue": [],
    "arthur-veldra": [],
    "barney-veldra": [],
    "barry-kyberon": ["ast-kyb-001:p1", "ast-kyb-001:p2", "ast-kyb-001:p3"],
    "barry-sentivue": [],
    "beatrice-aetheris": [],
    "beatrix-kyberon": [],
    "belinda-veldra": ["ast-vel-003:doc", "feedback:fb-vel-003"],
    "bella-aetheris": [],
    "ben-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
        "ast-hex-sub-013:transcript",
        "feedback:fb-hex-013",
    ],
    "bob-veldra": [],
    "bruce-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
        "ast-hex-sub-014:text",
        "feedback:fb-hex-014",
    ],
    "bucky-kyberon": [],
    "caleb-kyberon": [],
    "carol-kyberon": [],
    "casper-veldra": [
        "ast-vel-001:p1",
        "ast-vel-001:p2",
        "ast-vel-002:p1",
        "ast-vel-002:p2",
    ],
    "cedric-kyberon": [],
    "charlie-aetheris": [],
    "claire-kyberon": [],
    "claire-veldra": [],
    "clara-aetheris": ["ast-aet-003:p1", "ast-aet-003:p2"],
    "clark-kyberon": [],
    "clark-sentivue": [
        "ast-sen-002:transcript",
        "ast-sub-sen-012:transcript",
        "feedback:fb-sen-012",
    ],
    "clive-veldra": ["ast-vel-004:p1", "ast-vel-004:p2"],
    "daisy-sentivue": [],
    "danny-hexaloom": [],
    "daphne-kyberon": [
        "ast-kyb-001:p1",
        "ast-kyb-001:p2",
        "ast-kyb-001:p3",
        "ast-sub-kyb-001:transcript",
        "feedback:fb-kyb-001",
    ],
    "david-kyberon": [],
    "debra-veldra": [],
    "dexter-kyberon": [],
    "diana-sentivue": [],
    "dorothy-veldra": ["ast-vel-003:doc", "feedback:fb-vel-004"],
    "edward-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
        "ast-hex-002:transcript",
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-002:text",
        "ast-hex-sub-008:transcript",
        "feedback:fb-hex-002",
        "feedback:fb-hex-008",
    ],
    "elaine-kyberon": [],
    "elena-kyberon": ["ast-kyb-002:transcript"],
    "elias-sentivue": [],
    "elise-veldra": [],
    "ellen-aetheris": [],
    "elliot-veldra": [],
    "ernie-veldra": [],
    "ethan-hexaloom": [
        "ast-hex-002:transcript",
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-003:transcript",
        "ast-hex-sub-009:text",
        "feedback:fb-hex-003",
        "feedback:fb-hex-009",
    ],
    "eva-sentivue": ["ast-sen-002:transcript"],
    "faith-veldra": [],
    "felicia-veldra": [
        "ast-vel-001:p1",
        "ast-vel-001:p2",
        "ast-vel-002:p1",
        "ast-vel-002:p2",
        "feedback:fb-vel-001",
    ],
    "felicity-veldra": [],
    "fiona-veldra": [],
    "flora-sentivue": [],
    "frank-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
        "ast-hex-002:transcript",
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-001:transcript",
        "ast-hex-sub-007:transcript",
        "feedback:fb-hex-001",
        "feedback:fb-hex-007",
    ],
    "fred-sentivue": [],
    "gabriel-veldra": ["ast-vel-004:p1", "ast-vel-004:p2"],
    "gamora-kyberon": [],
    "gary-veldra": [],
    "george-aetheris": ["ast-aet-003:p1", "ast-aet-003:p2"],
    "gideon-aetheris": ["ast-aet-003:p1", "ast-aet-003:p2"],
    "gideon-sentivue": [],
    "gina-sentivue": [],
    "glenn-veldra": ["ast-vel-004:p1", "ast-vel-004:p2"],
    "grace-veldra": [
        "ast-vel-001:p1",
        "ast-vel-001:p2",
        "ast-vel-002:p1",
        "ast-vel-002:p2",
    ],
    "hal-hexaloom": [],
    "hannah-kyberon": [],
    "harvey-kyberon": [
        "ast-kyb-001:p1",
        "ast-kyb-001:p2",
        "ast-kyb-001:p3",
        "ast-kyb-002:transcript",
        "ast-sub-kyb-002:transcript",
        "feedback:fb-kyb-002",
    ],
    "harvey-sentivue": [],
    "hassan-veldra": [],
    "hazel-sentivue": [],
    "henry-aetheris": [],
    "holly-veldra": [],
    "hope-veldra": [],
    "hugo-aetheris": [],
    "hugo-sentivue": [],
    "ian-sentivue": [],
    "iris-sentivue": ["ast-sen-002:transcript"],
    "isaac-sentivue": ["ast-sen-001:p1", "ast-sen-001:p2"],
    "isaac-veldra": ["ast-vel-004:p1", "ast-vel-004:p2"],
    "isabella-kyberon": [],
    "ivan-veldra": [],
    "jack-aetheris": ["ast-aet-004:p1", "ast-aet-004:p2"],
    "jack-sentivue": [],
    "jade-veldra": ["ast-vel-003:doc"],
    "james-veldra": [],
    "jenny-veldra": ["ast-vel-003:doc"],
    "jerry-sentivue": [],
    "jessica-hexaloom": [],
    "jessica-sentivue": [],
    "john-sentivue": [],
    "johnny-hexaloom": [],
    "jonah-hexaloom": [],
    "julia-hexaloom": [],
    "julian-aetheris": [],
    "kai-sentivue": [],
    "kara-sentivue": [
        "ast-sen-001:p1",
        "ast-sen-001:p2",
        "ast-sub-sen-009:text",
        "feedback:fb-sen-009",
    ],
    "karl-aetheris": [],
    "kate-sentivue": ["ast-sen-001:p1", "ast-sen-001:p2"],
    "katelyn-veldra": [],
    "kenji-veldra": [],
    "kevin-veldra": [],
    "kyle-aetheris": [
        "ast-aet-001:p1",
        "ast-aet-001:p2",
        "ast-aet-002:p1",
        "ast-aet-002:p2",
        "ast-aet-sub-001:transcript",
        "feedback:fb-aet-001",
    ],
    "lana-aetheris": [],
    "laura-aetheris": [],
    "leo-aetheris": [
        "ast-aet-001:p1",
        "ast-aet-001:p2",
        "ast-aet-002:p1",
        "ast-aet-002:p2",
    ],
    "leo-veldra": [],
    "liam-sentivue": [],
    "logan-kyberon": [],
    "louis-sentivue": [],
    "lucy-aetheris": [],
    "luke-hexaloom": [],
    "luna-sentivue": [],
    "marcus-aetheris": [
        "ast-aet-004:p1",
        "ast-aet-004:p2",
        "ast-aet-sub-003:text",
        "feedback:fb-aet-003",
    ],
    "mateo-sentivue": [],
    "matt-hexaloom": [],
    "maya-sentivue": [],
    "mia-kyberon": [],
    "miles-kyberon": [
        "ast-kyb-002:transcript",
        "ast-sub-kyb-005:transcript",
        "feedback:fb-kyb-005",
    ],
    "milo-aetheris": [],
    "mina-aetheris": [],
    "moby-aetheris": [],
    "monica-sentivue": [
        "ast-sen-002:transcript",
        "ast-sub-sen-011:transcript",
        "feedback:fb-sen-011",
    ],
    "nadia-sentivue": [],
    "nancy-aetheris": [],
    "natasha-kyberon": ["ast-kyb-001:p1", "ast-kyb-001:p2", "ast-kyb-001:p3"],
    "nathan-veldra": [],
    "ned-sentivue": [],
    "nina-aetheris": [],
    "noah-sentivue": [],
    "nora-aetheris": [],
    "nova-sentivue": [],
    "olivia-aetheris": [],
    "olivia-hexaloom": [],
    "oscar-aetheris": [],
    "oscar-hexaloom": [],
    "oscar-kyberon": [],
    "otis-aetheris": [
        "ast-aet-004:p1",
        "ast-aet-004:p2",
        "ast-aet-sub-004:transcript",
        "feedback:fb-aet-004",
    ],
    "owen-aetheris": [],
    "owen-hexaloom": [
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-010:transcript",
        "feedback:fb-hex-010",
    ],
    "pam-veldra": ["ast-vel-004:p1", "ast-vel-004:p2", "feedback:fb-vel-005"],
    "pamela-sentivue": [
        "ast-sen-001:p1",
        "ast-sen-001:p2",
        "ast-sub-sen-007:transcript",
        "feedback:fb-sen-007",
    ],
    "peggy-aetheris": ["ast-aet-004:p1", "ast-aet-004:p2"],
    "penelope-hexaloom": [],
    "pete-kyberon": [],
    "peter-kyberon": [],
    "peter-veldra": [],
    "phoebe-sentivue": [],
    "piper-aetheris": [
        "ast-aet-001:p1",
        "ast-aet-001:p2",
        "ast-aet-002:p1",
        "ast-aet-002:p2",
    ],
    "priya-sentivue": [],
    "quentin-aetheris": [
        "ast-aet-001:p1",
        "ast-aet-001:p2",
        "ast-aet-002:p1",
        "ast-aet-002:p2",
    ],
    "quinn-aetheris": [],
    "quinn-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
    ],
    "quinton-hexaloom": [],
    "ralph-hexaloom": [
        "ast-hex-003:p1",
        "ast-hex-003:p2",
        "ast-hex-003:p3",
        "ast-hex-003:p4",
        "ast-hex-004:image",
        "ast-hex-005:transcript",
    ],
    "reed-hexaloom": [],
    "riley-aetheris": [],
    "riley-kyberon": [],
    "rose-aetheris": [
        "ast-aet-001:p1",
        "ast-aet-001:p2",
        "ast-aet-002:p1",
        "ast-aet-002:p2",
        "ast-aet-003:p1",
        "ast-aet-003:p2",
    ],
    "ross-aetheris": [],
    "ruby-hexaloom": [],
    "sam-kyberon": [],
    "sam-veldra": [],
    "sarah-veldra": [],
    "scott-kyberon": [],
    "selina-sentivue": [
        "ast-sen-002:transcript",
        "ast-sub-sen-010:text",
        "feedback:fb-sen-010",
    ],
    "seth-aetheris": [],
    "silas-hexaloom": [],
    "simon-veldra": [],
    "skyler-hexaloom": [
        "ast-hex-006:p1",
        "ast-hex-006:p2",
        "ast-hex-006:p3",
        "ast-hex-007:transcript",
        "ast-hex-008:image",
    ],
    "sophia-hexaloom": [
        "ast-hex-002:transcript",
        "ast-hex-sub-004:transcript",
        "feedback:fb-hex-004",
    ],
    "sophie-aetheris": [
        "ast-aet-003:p1",
        "ast-aet-003:p2",
        "ast-aet-sub-002:text",
        "feedback:fb-aet-002",
    ],
    "stella-aetheris": ["ast-aet-004:p1", "ast-aet-004:p2"],
    "steve-kyberon": [],
    "steven-sentivue": [],
    "sue-hexaloom": [],
    "tara-aetheris": [],
    "tasha-sentivue": [],
    "tessa-hexaloom": [
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-011:transcript",
        "feedback:fb-hex-011",
    ],
    "thea-hexaloom": [],
    "thor-kyberon": [],
    "tina-aetheris": [],
    "toby-aetheris": [],
    "tony-sentivue": [
        "ast-sen-001:p1",
        "ast-sen-001:p2",
        "ast-sub-sen-008:transcript",
        "feedback:fb-sen-008",
    ],
    "tyrion-hexaloom": ["ast-hex-002:transcript"],
    "ulysses-hexaloom": [],
    "ulysses-kyberon": [],
    "uma-hexaloom": [
        "ast-hex-001:p1",
        "ast-hex-001:p2",
        "ast-hex-001:p3",
        "ast-hex-001:p4",
        "ast-hex-001:p5",
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "ast-hex-sub-012:transcript",
        "feedback:fb-hex-012",
    ],
    "umar-kyberon": [],
    "uriel-hexaloom": [
        "ast-hex-006:p1",
        "ast-hex-006:p2",
        "ast-hex-006:p3",
        "ast-hex-007:transcript",
        "ast-hex-008:image",
        "feedback:fb-hex-016",
    ],
    "ursula-aetheris": [],
    "valerie-hexaloom": [
        "ast-hex-006:p1",
        "ast-hex-006:p2",
        "ast-hex-006:p3",
        "ast-hex-007:transcript",
        "ast-hex-008:image",
        "feedback:fb-hex-017",
    ],
    "vera-kyberon": [],
    "veronica-hexaloom": [
        "ast-hex-006:p1",
        "ast-hex-006:p2",
        "ast-hex-006:p3",
        "ast-hex-007:transcript",
        "ast-hex-008:image",
        "ast-hex-009:p1",
        "ast-hex-009:p2",
        "ast-hex-009:p3",
        "feedback:fb-hex-018",
    ],
    "victor-sentivue": [],
    "victor-veldra": [
        "ast-vel-001:p1",
        "ast-vel-001:p2",
        "ast-vel-002:p1",
        "ast-vel-002:p2",
    ],
    "viktor-kyberon": [],
    "vince-kyberon": [
        "ast-kyb-002:transcript",
        "ast-sub-kyb-006:transcript",
        "feedback:fb-kyb-006",
    ],
    "violet-veldra": [],
    "walter-kyberon": [],
    "wanda-hexaloom": [
        "ast-hex-002:transcript",
        "ast-hex-sub-006:transcript",
        "feedback:fb-hex-006",
    ],
    "wanda-kyberon": [],
    "wendy-aetheris": [],
    "will-aetheris": [],
    "winston-hexaloom": [],
    "wyatt-kyberon": [],
    "xander-kyberon": [],
    "xandra-kyberon": [
        "ast-kyb-001:p1",
        "ast-kyb-001:p2",
        "ast-kyb-001:p3",
        "ast-sub-kyb-003:text",
        "feedback:fb-kyb-003",
    ],
    "xara-hexaloom": [],
    "xavier-kyberon": [],
    "xena-hexaloom": [
        "ast-hex-003:p1",
        "ast-hex-003:p2",
        "ast-hex-003:p3",
        "ast-hex-003:p4",
        "ast-hex-004:image",
        "ast-hex-005:transcript",
    ],
    "xenia-kyberon": [],
    "yara-sentivue": [],
    "yara-veldra": [],
    "yoda-hexaloom": [],
    "yoda-kyberon": [],
    "yolanda-kyberon": [
        "ast-kyb-002:transcript",
        "ast-sub-kyb-004:transcript",
        "feedback:fb-kyb-004",
    ],
    "yusuf-sentivue": [],
    "zack-kyberon": [],
    "zane-hexaloom": [],
    "zane-kyberon": [],
    "zelda-hexaloom": [],
    "zora-hexaloom": [],
}
CORPUS_FINGERPRINT = "01c0a7aba71f922111c38fb96ea4dd5cb2a74756da9a755720bcd8488a53536d"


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
