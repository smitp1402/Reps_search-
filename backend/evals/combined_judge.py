"""One structured judge response with independent feedback keys for every AI rubric."""

import hashlib
import json

from evals.configure_langsmith import JUDGES, manifest_for

VERSION = "combined-v1"


def combined_manifest(model):
    rubric = "\n\n".join(metric + ": " + spec[2] for metric, spec in JUDGES.items())
    rubric = (
        "Evaluate every criterion independently. Return a separate score for every listed key; "
        "do not average criteria and do not let a strong score on one criterion imply a strong score on another. "
        "Use null when the criterion is inapplicable or evidence is missing. Keep the shared comment concise: "
        "name important failures and explain why any scores are null.\n\n" + rubric
    )
    manifest = manifest_for(
        "combined_ai",
        "Combined AI judge",
        ["question", "actual", "context", "reference"],
        rubric,
        model,
    )
    schema = manifest["kwargs"]["first"]["kwargs"]["schema"]
    schema["properties"].pop("combined_ai")
    for metric in JUDGES:
        schema["properties"][metric] = {
            "type": ["number", "null"],
            "minimum": 0,
            "maximum": 1,
        }
    schema["required"] = ["comment", *JUDGES]
    return manifest


def prepare_request(manifest, outputs, inputs, reference):
    structured = manifest["kwargs"]["first"]["kwargs"]
    template = structured["messages"][0]["kwargs"]["prompt"]["kwargs"]["template"]
    values = {
        "question": inputs.get("question"),
        "actual": outputs["answer"],
        "context": outputs["evaluation_context"],
        "reference": reference,
    }
    prompt = template.format(
        **{
            key: json.dumps(value, ensure_ascii=False, default=str)
            for key, value in values.items()
        }
    )
    schema = dict(structured["schema"])
    schema.pop("strict", None)
    return prompt, schema


def parse_response(text):
    value = json.loads(text)
    if not isinstance(value.get("comment"), str):
        raise TypeError("Combined judge must return a comment.")
    if set(value) != {"comment", *JUDGES}:
        raise ValueError(
            "Combined judge must return all configured scores and no unknown fields."
        )
    for metric in JUDGES:
        score = value[metric]
        if score is not None and (
            isinstance(score, bool)
            or not isinstance(score, int | float)
            or not 0 <= score <= 1
        ):
            raise ValueError("Combined judge score is outside the rubric range.")
    return value


def manifest_hash(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
