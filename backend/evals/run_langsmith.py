"""Run the real application and the saved evaluators on uploaded LangSmith datasets."""

import argparse
import contextvars
import importlib.util
import json
import logging
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from langsmith import Client
from langsmith.wrappers import wrap_openai
from openai import OpenAI

from app.access.directory import list_users
from app.core.config import load_settings
from app.db.connection import connect
from app.engine import build_engine
from app.pipeline import orchestrator, structured
from app.pipeline.retriever import search
from evals.combined_judge import (
    VERSION,
    combined_manifest,
    manifest_hash,
    parse_response,
    prepare_request,
)
from evals.configure_langsmith import CODE, JUDGES
from evals.export_langsmith import load_fixture
from evals.harness import ask, scope_of
from loader.fingerprint import LOADER_VERSION, fingerprint_of

HERE = Path(__file__).resolve().parent
FILES = HERE / "langsmith"


class Benchmark:
    """Capture real function results without substituting search or model responses."""

    def __init__(self, settings):
        self.settings = settings
        self.engine = build_engine(settings)
        self.parents, self.users, _, self.fingerprint = load_fixture()
        self.lock = threading.Lock()
        self.count = 0
        self.original_retrieve = orchestrator._retrieve
        self.original_grounded = orchestrator._grounded

    def preflight(self):
        expected = fingerprint_of(
            self.settings.data_dir,
            version=f"{LOADER_VERSION}|{self.settings.embedding_model}|{self.settings.embedding_dimensions}",
        )
        with connect(self.settings) as db:
            row = db.execute(
                "SELECT input_fingerprint FROM load_run WHERE status='succeeded' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row or row[0] != expected:
            raise ValueError(
                "Loaded corpus/model fingerprint differs from the benchmark fixture."
            )
        self.engine.qdrant.get_collection(self.settings.qdrant_collection)

    def __call__(self, inputs):
        with (
            self.lock
        ):  # Instrumentation and query-log capture are deliberately serial.
            started = time.perf_counter()
            user = self.users[inputs["test_user"]]
            operation = inputs["operation"]
            result = {
                "answer": "",
                "tier": None,
                "outcome": "error",
                "citations": [],
                "retrieved_source_ids": [],
                "cited_source_ids": [],
                "corpus_fingerprint": self.fingerprint,
            }
            evidence, citation_sources, record_evidence = [], {}, []
            try:
                if operation == "check_inactive_user":
                    with self.engine.connect() as db:
                        active = db.execute(
                            "SELECT is_active FROM users WHERE id = %s", [user.id]
                        ).fetchone()[0]
                        listed = {item.id for item in list_users(db, user.company_id)}
                    scope = scope_of(self.engine, user.username)
                    result.update(
                        active=active,
                        selectable=user.id in listed,
                        scope=asdict(scope) if scope else None,
                        outcome="answered",
                        tier="inactive_user_check",
                    )
                else:
                    scope = scope_of(self.engine, user.username)
                    if scope is None:
                        raise ValueError("Expected active fixture user has no scope.")
                    if operation == "retrieve":
                        vector = self.engine.embedder.embed([inputs["question"]])[0]
                        sources = search(
                            self.engine.qdrant,
                            self.settings.qdrant_collection,
                            scope,
                            vector,
                            limit=5,
                        )
                        evidence.extend(asdict(item) for item in sources)
                        result.update(outcome="answered", tier="retrieval_only")
                    else:

                        def capture_retrieve(engine, actual_scope, query, kinds):
                            sources = self.original_retrieve(
                                engine, actual_scope, query, kinds
                            )
                            evidence.extend(asdict(item) for item in sources)
                            return sources

                        def capture_grounded(engine, found, run):
                            first = len(run.record_citations) + 1
                            for index, source in enumerate(found.sources, first):
                                citation_sources[index] = source.chunk_id
                            return self.original_grounded(engine, found, run)

                        # A context-managed wrapper only observes original function results.
                        with (
                            patch.object(
                                orchestrator, "_retrieve", side_effect=capture_retrieve
                            ),
                            patch.object(
                                orchestrator, "_grounded", side_effect=capture_grounded
                            ),
                        ):
                            got = ask(self.engine, scope, inputs["question"])
                        result.update(
                            answer=got.text,
                            outcome=got.outcome,
                            tier=got.tier,
                            citations=[item.model_dump() for item in got.citations],
                            first_text_seconds=got.first_text_seconds,
                            app_total_seconds=got.total_seconds,
                            check_results=got.record,
                        )
                        if got.error:
                            result["benchmark_error"] = got.error
                        # Structured-score replies use the user's feedback records, not vector retrieval.
                        if got.tier == "structured" or any(
                            item.kind == "feedback" for item in got.citations
                        ):
                            with self.engine.connect(scope.user_id) as db:
                                record_evidence.extend(
                                    asdict(row)
                                    for row in structured.load_scores(db, scope)
                                )
                        for citation in got.citations:
                            source_id = citation_sources.get(citation.index)
                            if source_id:
                                result["cited_source_ids"].append(source_id)
                            elif citation.kind == "feedback":
                                matches = [
                                    item.piece.key
                                    for item in self.parents
                                    if item.piece.kind == "feedback"
                                    and item.owner.user_id == scope.user_id
                                    and f'"{citation.location}"' in item.piece.text
                                ]
                                if not matches:
                                    raise ValueError(
                                        "A feedback citation could not be resolved to a fixture source ID."
                                    )
                                result["cited_source_ids"].extend(matches)
                            else:
                                raise ValueError(
                                    "A citation could not be resolved to its actual source ID."
                                )
                result["retrieved_source_ids"] = list(
                    dict.fromkeys(item["chunk_id"] for item in evidence)
                )
                result["cited_source_ids"] = list(
                    dict.fromkeys(result["cited_source_ids"])
                )
            except Exception as error:  # noqa: BLE001 - retain failed cases in the experiment
                result.update(outcome="error", benchmark_error=type(error).__name__)
            result["evaluation_context"] = {
                "tier": result["tier"],
                "outcome": result["outcome"],
                "retrieved_sources": evidence,
                "citation_source_ids": citation_sources,
                "citations": result["citations"],
                "structured_records": record_evidence,
            }
            result["total_seconds"] = time.perf_counter() - started
            self.count += 1
            print(
                f"Target {self.count}: {user.username} / {operation} -> {result['outcome']}/{result['tier']} ({result['total_seconds']:.1f}s)",
                flush=True,
            )
            return result


def load_code_functions():
    functions = {}
    for metric in CODE:
        path = FILES / "evaluators" / (metric + ".py")
        spec = importlib.util.spec_from_file_location("reps_eval_" + metric, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        functions[metric] = module.perform_eval
    return functions


class Scorer:
    def __init__(self, settings, receipt, judge_mode="combined"):
        self.receipt = receipt
        self.code = load_code_functions()
        self.judge = wrap_openai(
            OpenAI(
                api_key=settings.openai_api_key.get_secret_value(),
                timeout=45,
                max_retries=1,
            )
        )
        self.model = receipt["judge_model"]["model"]
        self.judge_mode = judge_mode
        self.combined_manifest = combined_manifest(self.model)
        self.combined_hash = manifest_hash(self.combined_manifest)
        self.judge_calls = 0
        self.state_lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.judge_errors = []
        self.rows = []

    def judge_one(self, metric, outputs, inputs, reference):
        manifest = json.loads(
            (FILES / "evaluators" / (metric + ".prompt.json")).read_text(
                encoding="utf-8"
            )
        )
        structured_prompt = manifest["kwargs"]["first"]["kwargs"]
        prompt = structured_prompt["messages"][0]["kwargs"]["prompt"]["kwargs"][
            "template"
        ]
        values = {
            "question": inputs.get("question"),
            "actual": outputs["answer"],
            "context": outputs["evaluation_context"],
            "reference": reference,
        }
        prompt = prompt.format(
            **{
                key: json.dumps(value, ensure_ascii=False, default=str)
                for key, value in values.items()
            }
        )
        schema = dict(structured_prompt["schema"])
        schema.pop("strict", None)
        try:
            with self.state_lock:
                self.judge_calls += 1
            response = self.judge.responses.create(
                model=self.model,
                input=prompt,
                reasoning={"effort": "none"},
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "reps_" + metric,
                        "schema": schema,
                        "strict": True,
                    }
                },
                max_output_tokens=1600,
                store=False,
            )
            value = json.loads(response.output_text)
            score = value[metric]
            if score is not None and (
                not isinstance(score, int | float) or not 0 <= score <= 1
            ):
                raise ValueError("Judge score is outside the rubric range.")
            return {
                "key": metric,
                "score": score,
                "comment": value["comment"],
                "evaluator_info": {
                    "evaluator_id": self.receipt["evaluators"][metric]["id"],
                    "judge_model": self.model,
                },
            }
        except Exception as error:  # noqa: BLE001 - expose grading failures rather than fabricated scores
            self.judge_errors.append({"metric": metric, "error": type(error).__name__})
            return {
                "key": metric,
                "score": None,
                "comment": "Judge failed: " + type(error).__name__,
            }

    def judge_combined(self, outputs, inputs, reference):
        prompt, schema = prepare_request(
            self.combined_manifest, outputs, inputs, reference
        )
        try:
            with self.state_lock:
                self.judge_calls += 1
            response = self.judge.responses.create(
                model=self.model,
                input=prompt,
                reasoning={"effort": "none"},
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "reps_combined_ai",
                        "schema": schema,
                        "strict": True,
                    }
                },
                max_output_tokens=6000,
                store=False,
            )
            value = parse_response(response.output_text)
            return [
                {
                    "key": metric,
                    "score": value[metric],
                    "comment": value["comment"],
                    "evaluator_info": {
                        "execution_mode": VERSION,
                        "rubric_evaluator_id": self.receipt["evaluators"][metric]["id"],
                        "combined_prompt_sha256": self.combined_hash,
                        "judge_model": self.model,
                    },
                }
                for metric in JUDGES
            ]
        except Exception as error:  # noqa: BLE001 - a failed batch leaves every AI score unscored
            self.judge_errors.append(
                {"metric": "combined_ai", "error": type(error).__name__}
            )
            return [
                {
                    "key": metric,
                    "score": None,
                    "comment": "Combined judge failed: " + type(error).__name__,
                }
                for metric in JUDGES
            ]

    def __call__(self, run, example):
        raw_run = {"inputs": run.inputs, "outputs": run.outputs or {}}
        raw_example = {
            "inputs": example.inputs,
            "outputs": example.outputs or {},
            "metadata": example.metadata or {},
        }
        outputs, reference = raw_run["outputs"], raw_example["outputs"]
        suite = raw_example["metadata"]["suite"]
        scores = [
            {
                "key": "application_success",
                "score": float(outputs.get("outcome") in ("answered", "refused")),
            }
        ]
        for metric, (_, suites) in CODE.items():
            if suite not in suites:
                continue
            try:
                result = self.code[metric](raw_run, raw_example)
                if result:
                    scores.extend(
                        {
                            "key": key,
                            "score": value,
                            "comment": "Deterministic saved evaluator.",
                        }
                        for key, value in result.items()
                    )
                else:
                    scores.append(
                        {
                            "key": metric,
                            "score": None,
                            "comment": "Not scored: inapplicable or required relevance labels remain unreviewed.",
                        }
                    )
            except (TypeError, ValueError, KeyError) as error:
                scores.append(
                    {
                        "key": metric,
                        "score": None,
                        "comment": "Scoring prerequisite error: "
                        + type(error).__name__,
                    }
                )
        if (
            suite != "retrieval"
            and example.inputs.get("operation") == "ask"
            and outputs.get("outcome") in ("answered", "refused")
            and self.judge_mode != "hosted"
        ):
            if self.judge_mode == "combined":
                scores.extend(self.judge_combined(outputs, example.inputs, reference))
            else:
                futures = [
                    self.pool.submit(
                        contextvars.copy_context().run,
                        self.judge_one,
                        metric,
                        outputs,
                        example.inputs,
                        reference,
                    )
                    for metric in JUDGES
                ]
                scores.extend(future.result() for future in futures)
        self.rows.append(
            {
                "scenario_id": raw_example["metadata"]["scenario_id"],
                "suite": suite,
                "run_id": str(run.id),
                "outcome": outputs.get("outcome"),
                "tier": outputs.get("tier"),
                "total_seconds": outputs.get("total_seconds"),
                "scores": scores,
            }
        )
        return {"results": scores}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--suite", choices=["acceptance", "attacks", "retrieval"], action="append"
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--scenario", action="append", help="Run only these IDs.")
    # hosted: LangSmith's dataset judges score; code checks stay local only.
    parser.add_argument(
        "--judge-mode", choices=["hosted", "combined", "separate"], default="hosted"
    )
    args = parser.parse_args()
    settings = load_settings()
    if settings.ai_mode != "live":
        raise ValueError("Real benchmark requires AI_MODE=live.")
    upload = json.loads((FILES / "upload-receipt.json").read_text(encoding="utf-8"))
    receipt = json.loads((FILES / "evaluator-receipt.json").read_text(encoding="utf-8"))
    benchmark = Benchmark(settings)
    benchmark.preflight()
    scorer = Scorer(settings, receipt, judge_mode=args.judge_mode)
    client = Client(
        api_url=settings.langsmith_endpoint,
        api_key=settings.langsmith_api_key.get_secret_value(),
        workspace_id=settings.langsmith_workspace_id or None,
    )
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=HERE,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    run_receipt = {
        "experiments": {},
        "corpus_fingerprint": benchmark.fingerprint,
        "git_commit": revision,
        "mode": "live",
        "num_repetitions": 1,
        "hosted_automatic_rules_remain_paused": True,
        "grading_execution": (
            "LangSmith hosted dataset judges; code checks local only"
            if args.judge_mode == "hosted"
            else "SDK using saved code and prompt definitions"
        ),
        "preliminary_labels": True,
        "judge_mode": args.judge_mode,
        "combined_prompt_sha256": scorer.combined_hash
        if args.judge_mode == "combined"
        else None,
    }
    hosted = args.judge_mode == "hosted"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    output = FILES / ("run-" + stamp + ".json")
    try:
        for suite in args.suite or ["acceptance", "attacks", "retrieval"]:
            dataset = upload["datasets"][suite]
            examples = list(client.list_examples(dataset_id=dataset["id"]))
            examples.sort(key=lambda item: item.metadata["scenario_id"])
            if args.scenario:
                examples = [
                    item
                    for item in examples
                    if item.metadata["scenario_id"] in args.scenario
                ]
            if not examples:
                continue
            if args.limit:
                examples = examples[: args.limit]
            print("Starting suite:", suite, "examples:", len(examples), flush=True)
            results = client.evaluate(
                benchmark,
                data=examples,
                evaluators=[] if hosted else [scorer],
                experiment_prefix="reps-" + suite + "-" + stamp,
                description=(
                    "Live benchmark. AI judges run as LangSmith dataset evaluators; deterministic code checks run locally and are not sent. Direct app pipeline entry point; not an MCP transport benchmark."
                    if hosted
                    else "Preliminary live benchmark. Saved Reps evaluator definitions executed through the SDK; unreviewed ranking labels are not scored. Direct app pipeline entry point; not an MCP transport benchmark."
                ),
                metadata={
                    "application": "reps-search",
                    "suite": suite,
                    "git_commit": revision,
                    "corpus_fingerprint": benchmark.fingerprint,
                    "classifier_model": settings.classifier_model,
                    "answer_model": settings.answer_model,
                    "judge_model": scorer.model,
                    "entry_point": "shared_pipeline",
                    "label_status": "preliminary",
                    "judge_mode": args.judge_mode,
                },
                max_concurrency=1,
                num_repetitions=1,
                blocking=True,
            )
            rows = list(results)
            if hosted:
                # Local regression record only; nothing is written to LangSmith.
                for row in rows:
                    scorer(row["run"], row["example"])
            project = client.read_project(project_name=results.experiment_name)
            run_receipt["experiments"][suite] = {
                "name": results.experiment_name,
                "id": str(project.id),
                "url": project.url,
                "dataset_url": dataset["url"],
                "examples": len(rows),
            }
            run_receipt["results"] = scorer.rows
            run_receipt["judge_errors"] = scorer.judge_errors
            output.write_text(
                json.dumps(run_receipt, indent=2, default=str) + "\n", encoding="utf-8"
            )
            print(
                "Completed suite:",
                suite,
                "experiment:",
                results.experiment_name,
                flush=True,
            )
            client.flush(timeout=20)
            # A broken judge connection should not fan out across the full benchmark.
            if scorer.judge_errors and all(
                row["score"] is None
                for result in scorer.rows
                for row in result["scores"]
                if row["key"] in JUDGES
            ):
                raise RuntimeError(
                    "All AI judges failed; progress saved instead of continuing paid retries."
                )
    finally:
        run_receipt["results"] = scorer.rows
        run_receipt["judge_errors"] = scorer.judge_errors
        run_receipt["judge_calls"] = scorer.judge_calls
        output.write_text(
            json.dumps(run_receipt, indent=2, default=str) + "\n", encoding="utf-8"
        )
        scorer.pool.shutdown(wait=True)
        scorer.judge.close()
        benchmark.engine.qdrant.close()
        client.close(timeout=15)
    print("Saved run receipt:", output, flush=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
