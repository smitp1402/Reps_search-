"""Grade recorded real app outputs with one combined AI call per answer."""

import argparse
import asyncio
import copy
import json
import time
from pathlib import Path

from langsmith import Client, get_current_run_tree

from app.core.config import load_settings
from evals.run_langsmith import FILES, Scorer


class RecordedTarget:
    def __init__(self, records):
        self.records = records

    def __call__(self, inputs):
        run = get_current_run_tree()
        example_id = str(run.reference_example_id) if run else None
        if example_id not in self.records:
            raise ValueError(
                "Replay requires the exact reference example ID; ambiguous duplicate questions are not matched by text."
            )
        record = self.records[example_id]
        if inputs != record["inputs"]:
            raise ValueError(
                "Dataset inputs changed since the recorded application run."
            )
        outputs = copy.deepcopy(record["outputs"])
        outputs.update(
            output_origin="recorded_live_app_output",
            source_run_id=record["source_run_id"],
            source_experiment_id=record["source_experiment_id"],
        )
        return outputs


async def fetch_recorded(client, source, suites, examples):
    rows = {(row["suite"], row["scenario_id"]): row for row in source["results"]}
    semaphore = asyncio.Semaphore(8)

    async def fetch(suite, example):
        prior = rows[(suite, example.metadata["scenario_id"])]
        project_id = source["experiments"][suite]["id"]
        async with semaphore:
            run = await client.runs.retrieve(
                prior["run_id"],
                project_id=project_id,
                selects=["ID", "INPUTS", "OUTPUTS"],
            )
        if run.inputs != example.inputs or not isinstance(run.outputs, dict):
            raise ValueError("Recorded run does not match the current dataset example.")
        return str(example.id), {
            "inputs": run.inputs,
            "outputs": run.outputs,
            "source_run_id": prior["run_id"],
            "source_experiment_id": project_id,
        }

    pairs = await asyncio.gather(
        *(fetch(suite, example) for suite in suites for example in examples[suite])
    )
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_receipt", type=Path)
    args = parser.parse_args()
    source = json.loads(args.source_receipt.read_text(encoding="utf-8"))
    settings = load_settings()
    client = Client(
        api_url=settings.langsmith_endpoint,
        api_key=settings.langsmith_api_key.get_secret_value(),
        workspace_id=settings.langsmith_workspace_id or None,
    )
    configuration = json.loads(
        (FILES / "evaluator-receipt.json").read_text(encoding="utf-8")
    )
    datasets = json.loads((FILES / "upload-receipt.json").read_text(encoding="utf-8"))[
        "datasets"
    ]
    suites = ["acceptance", "attacks", "retrieval"]
    scorer = Scorer(settings, configuration, judge_mode="combined")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    result_path = FILES / ("combined-run-" + stamp + ".json")
    receipt = {
        "experiments": {},
        "source_receipt": str(args.source_receipt),
        "source_git_commit": source["git_commit"],
        "corpus_fingerprint": source["corpus_fingerprint"],
        "judge_mode": "combined",
        "combined_prompt_sha256": scorer.combined_hash,
        "application_calls": 0,
        "reused_actual_application_outputs": True,
        "hosted_automatic_rules_remain_paused": True,
        "preliminary_labels": True,
        "target_latency_is_replay_latency": True,
    }
    try:
        examples = {
            suite: sorted(
                client.list_examples(dataset_id=datasets[suite]["id"]),
                key=lambda example: example.metadata["scenario_id"],
            )
            for suite in suites
        }
        cache = FILES / ("recorded-outputs-" + args.source_receipt.stem + ".json")
        if cache.exists():
            records = json.loads(cache.read_text(encoding="utf-8"))
            if set(records) != {
                str(example.id) for group in examples.values() for example in group
            }:
                raise ValueError("Cached example IDs differ from dataset IDs.")
        else:
            records = asyncio.run(fetch_recorded(client, source, suites, examples))
            cache.write_text(
                json.dumps(records, ensure_ascii=False, default=str) + "\n",
                encoding="utf-8",
            )
        target = RecordedTarget(records)
        (FILES / "evaluators" / "combined_ai.prompt.json").write_text(
            json.dumps(scorer.combined_manifest, indent=2) + "\n", encoding="utf-8"
        )
        print(
            "Loaded",
            len(records),
            "recorded real app outputs; no app calls will be repeated.",
            flush=True,
        )
        for suite in suites:
            print("Combined grading:", suite, len(examples[suite]), "cases", flush=True)
            results = client.evaluate(
                target,
                data=examples[suite],
                evaluators=[scorer],
                experiment_prefix="reps-combined-" + suite + "-" + stamp,
                description="One combined AI judge call per eligible answer, retaining separate metric keys. Reuses actual outputs from the prior live shared-pipeline benchmark; target latency is replay time, not app latency. Original app timings remain in output fields. Retrieval labels remain unreviewed.",
                metadata={
                    "application": "reps-search",
                    "suite": suite,
                    "judge_mode": "combined",
                    "combined_prompt_sha256": scorer.combined_hash,
                    "source_experiment_id": source["experiments"][suite]["id"],
                    "source_git_commit": source["git_commit"],
                    "output_origin": "recorded_live_app_output",
                    "label_status": "preliminary",
                },
                max_concurrency=4,
                num_repetitions=1,
                blocking=True,
            )
            rows = list(results)
            receipt["experiments"][suite] = {
                "id": str(results.experiment_id),
                "name": results.experiment_name,
                "url": results.url,
                "examples": len(rows),
                "source_experiment_id": source["experiments"][suite]["id"],
            }
            receipt.update(
                results=scorer.rows,
                judge_errors=scorer.judge_errors,
                judge_calls=scorer.judge_calls,
            )
            result_path.write_text(
                json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8"
            )
            print(
                "Completed:",
                suite,
                "judge calls so far:",
                scorer.judge_calls,
                flush=True,
            )
            client.flush(timeout=20)
        print(
            "Complete:",
            len(scorer.rows),
            "cases;",
            scorer.judge_calls,
            "combined AI calls;",
            len(scorer.judge_errors),
            "judge errors.",
            flush=True,
        )
    finally:
        receipt.update(
            results=scorer.rows,
            judge_errors=scorer.judge_errors,
            judge_calls=scorer.judge_calls,
        )
        result_path.write_text(
            json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8"
        )
        scorer.pool.shutdown(wait=True)
        scorer.judge.close()
        client.close(timeout=20)
    print("Receipt:", result_path, flush=True)


if __name__ == "__main__":
    main()
