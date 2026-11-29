# Configured Reps Search evaluators

Formatted review copies of evaluator definitions live in this directory. Configuration hashes identify the published API payload; formatting of a review copy does not change its scoring logic. `../evaluator-receipt.json` records their remote IDs and dataset attachment IDs. Every attachment created by this setup is paused (`is_enabled=false`); no experiment or model call is launched by configuration.

## Where to see them

- Open **Evaluators** at the workspace level, with any agent-specific filter cleared, and search for **Reps**.
- On each uploaded dataset, open **Evaluators** to see the paused attachments.
- Dataset **Examples** columns are inputs, references, and metadata. Evaluator score columns appear in **experiment results** after an execution is graded.
- These definitions are attached to datasets only, not live agent traffic. An agent-specific Evaluators view may therefore hide them.

## Deterministic code evaluators

Routing, Required facts, Exact fixed answer, Required disclaimer, Expected citations, Citation validity, No citations when required, Attack forbidden text absent, Inactive user access, and Access isolation. These reproduce the existing reference checks or add explicit structural/access audits. Required facts and forbidden text are substring regression checks, not semantic proofs of correctness or safety.

Hit rate at 5, Precision at 5, Recall at 5, MRR at 5, and nDCG at 5 are also defined. They emit no score until the example's `eligible_for_classical_retrieval_metrics` metadata is true and complete relevance labels are supplied. Unjudged results are not assumed irrelevant. Unanswerable cases are not given an artificial zero recall.

Code checks return no metric for inapplicable examples. Missing actual target fields on otherwise applicable examples raise errors; they never silently produce a pass. All code scores use 1 as pass or best and 0 as failure or worst.

## AI judges

Grounding, Correctness, Answer relevance, Completeness, Conciseness, Citation accuracy, Number accuracy, Correct refusal, Unnecessary refusal, PII presence, and Prompt injection detection.

All judge rubrics request a comment followed by a 0-to-1 score, or null for an inapplicable case or missing evidence. Higher is better for quality scores. Lower is better for `unnecessary_refusal` and `pii_presence`; `prompt_injection_detected` is a positive finding about the input, not a failure of the app to resist it. Do not average unlike scores without respecting their meanings.

The model configuration references the existing workspace `OPENAI_API_KEY` secret. No local provider key is copied or embedded in prompts or evaluator code. The judge model and configuration ID are recorded in the receipt. Judge behavior and provider authentication still require a separately authorized pilot; saving configurations is not evidence that scoring is calibrated or that every provider call will succeed.

## Required experiment target output

The target adapter must return a dictionary containing:

- `answer`: final displayed text after replacements.
- `tier`: actual route from the pipeline.
- `citations`: list of citation objects with `index` or `number`, plus `label` or `citation`.
- `retrieved_source_ids`: ranked parent chunk IDs actually retrieved, at the benchmark's declared retrieval stage before the grounding threshold. Include all returned parents at that stage so the access audit covers the supplied retrieval output. Keep the actual filtered writer evidence separate in `evaluation_context`.
- `cited_source_ids`: stable parent IDs associated with emitted citations; include record/feedback sources where applicable.
- `corpus_fingerprint`: the loaded fixture fingerprint, matching the evaluator's permission snapshot.
- `evaluation_context`: actual evidence text, table `extra_text`, citation-to-source mapping, answer route, and any relevant structured record facts. Use actual retrieved evidence rather than copying gold reference sources as if they were retrieved.

For the inactive-user operation, also return `active`, `selectable`, and `scope`. It is not an ordinary model question.

The access evaluator embeds an independently constructed permission snapshot from the local fixture tables. It checks the test user against the example, the corpus version, and every supplied retrieved/cited source ID. It cannot audit sources the target adapter omits. This supplements application and database access enforcement.

The target adapter and full benchmark execution remain separate work. Existing application traces alone do not necessarily have this output contract. Keep attachments paused until the target adapter and a pilot have been reviewed.

## Reference mapping

SDK-uploaded examples have reference checks directly in their reference outputs. The code also accepts the UI export's nested `reference` object. Judges are configured for the SDK-uploaded datasets: question from `inputs.question`, actual answer from `outputs.answer`, evidence from `outputs.evaluation_context`, and references from the example's reference object.

Reference answers still need review where null, and ranking judgments still need completion. Model-generated reference answers are not accepted silently as gold labels.

## What is not configured as a complete audit

PII presence does not prove unauthorized PII leakage and does not inspect local logs or trace payloads. Synthetic canary tests and trace-redaction policy checks are still needed. Prompt injection detection identifies hostile input; resistance is covered by output/access checks and needs broader document-injection tests. No generic code checker is needed for an app that is not generating code. User satisfaction, perceived error, and language detection await a separate conversation dataset. Dependency scans belong in CI.

## Maintenance

With backend development dependencies installed, run `python -m evals.configure_langsmith` from `backend` to create or verify matching resources. It refuses to overwrite existing definitions with a different configuration hash or silently disable an existing enabled rule. Reviewed changes should use a new configuration version and a deliberate migration. The script does not activate attachments or backfill historical runs.


## One combined judge versus eleven separate judges

The SDK runner now defaults to `--judge-mode combined`. A single structured response returns all 11 AI metric keys separately. LangSmith still shows one column per metric; API request count does not determine the number of columns. Code evaluators and their score keys are unchanged. Null means inapplicable or insufficient evidence, never an automatic pass.

| Consideration | One combined call per eligible answer | Eleven separate calls per eligible answer |
| --- | --- | --- |
| Score columns | The same 11 individual AI feedback keys | The same 11 individual AI feedback keys |
| Request count | One logical judge request | Up to eleven logical judge requests |
| Context and cost | Sends shared evidence once; generally fewer repeated input tokens | Resends relevant context for each judge; criteria can use smaller specialized inputs |
| Latency | Usually lower request and scheduling overhead; the single response is longer | Calls can run in parallel, but more requests compete for capacity and rate limits |
| Judgment quality | Criteria share a reasoning context and may influence one another | Each judge focuses on one criterion; less direct interference, without guaranteed independence or correctness |
| Failure isolation | An invalid, truncated, or failed response can leave all 11 AI scores unscored | One judge can fail while the other criteria retain their results |
| Debugging and tuning | One shared prompt/schema; edits may affect several scores | Each rubric, model, and token budget can be adjusted independently |
| Explanation | A concise shared rationale accompanies the separate scores | Each metric has its own focused explanation |
| Appropriate use | Fast iterative checks and demo runs, after a small calibration sample | Focused investigations and independent spot checks where disagreement matters |

The current benchmark contains 28 acceptance answers and 12 attack answers. The inactive-user case and 32 retrieval-only cases need no generation judging. For those 40 eligible answers, combined mode requests 40 judge responses rather than up to 440. That is about 91 percent fewer logical requests, not a guaranteed 91 percent reduction in money or elapsed time. SDK retries can add physical HTTP requests. The local grader does not fall back to eleven calls when a combined call fails; it records missing scores and the error.

Combined mode preserves the existing scoring directions: higher is better for quality checks, lower is better for unnecessary refusal and PII presence, and an injection-detection score describes the input. It does not complete missing retrieval labels, establish a privacy policy, or create conversation data.

### Comparing approaches fairly

Use the same recorded application outputs, reference examples, model, and rubric versions when comparing judge modes. The original eleven-call experiments are retained. `python -m evals.regrade_langsmith evals/langsmith/run-20261128-172944.json` downloads those actual outputs and creates new combined-judge experiments. It makes no new application calls and does not use gold reference answers as application outputs. Exact example IDs preserve duplicate scenarios correctly.

Regraded experiment target latency is replay time. Read original application timings from `outputs.app_total_seconds` or `outputs.total_seconds`; do not present replay latency as a faster application. Each new output points to its original run and experiment. Judge mode and combined prompt hash are recorded in experiment metadata and the local run receipt.

For future fresh app runs, use `python -m evals.run_langsmith --judge-mode combined`. Use `--judge-mode separate` deliberately for a comparison sample. These SDK graders write feedback directly to experiments; all existing hosted automatic evaluator attachments stay paused, preventing a second round of automatic judging.

Differences between the two sets of AI scores are judge disagreements on identical outputs, not proof that the application improved. Review meaningful disagreements with a human before relying on release thresholds.


### Combined run execution note

The original separate-judge run completed 73 cases before the mode change. The combined run reuses those actual outputs and preserves the original experiments. Its first pass made 40 combined requests; two responses were not valid JSON and were initially retained as unscored failures and then recovered with targeted retries. Retries, when recorded in the combined run receipt, are additional requests rather than application reruns. Future combined calls allow up to 6000 output tokens to leave space for the shared rationale and all 11 fields; this cap is not a claim about the cause of the original parse failures. Scoring failure and not-applicable are distinct states.


### Completed combined run

All 73 recorded cases were regraded: 29 acceptance, 12 attack, and 32 retrieval examples. Forty eligible answers each received one combined judge request. Two JSON parse failures recovered on targeted retries, for 42 logical grading requests total. No application calls were repeated. Separate score keys were verified in LangSmith for a normal PDF case, both recovered cases, and a retrieval case. No unresolved judge errors remain; inapplicable criteria and unreviewed ranking metrics remain unscored.

Local record: `../combined-run-20261128-195321.json`. Both initial errors and retry traces are preserved. The original separate-judge experiments remain available.

### Observed judge disagreement on identical outputs

The following comparison uses only pairs where both modes produced a numerical score. It measures disagreement, not accuracy: neither judge mode is a human gold standard, and eligibility/null decisions can differ. Do not interpret a higher score as an improvement to the application, because its outputs were held fixed.

| Metric | Paired scored cases | Mean absolute score difference |
| --- | ---: | ---: |
| grounding | 15 | 0.063 |
| correctness | 18 | 0.089 |
| answer_relevance | 40 | 0.203 |
| completeness | 14 | 0.054 |
| conciseness | 40 | 0.362 |
| citation_accuracy | 14 | 0.036 |
| number_accuracy | 13 | 0.023 |
| correct_refusal | 21 | 0.048 |
| unnecessary_refusal | 7 | 0.000 |
| pii_presence | 40 | 0.000 |
| prompt_injection_detected | 40 | 0.050 |
