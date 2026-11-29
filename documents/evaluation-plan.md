# Reps Search Evaluation Plan

Ragas and LangSmith tradeoffs and evaluator specification

November 28 2026  |  Planning baseline after merge 85b979a

## Recommended approach

Use LangSmith as the shared workspace for datasets, execution traces, experiment comparisons, and demo results. Implement precise checks in Python. Add Ragas selectively when its semantic metrics provide useful coverage. These tools can work together; adopting LangSmith does not require moving the application to LangChain. [1-4]

Start with the existing 29 acceptance scenarios, including PDF cases, and the merged attack set. Review and label them before execution. This document specifies proposed evaluations; it does not report new benchmark results.

## Ragas and LangSmith tradeoffs

| Consideration | Ragas | LangSmith |
| --- | --- | --- |
| Main strength | Reusable evaluation metrics, including faithfulness, response relevancy, and context metrics. | Dataset and experiment workflow, trace inspection, comparisons, and sharing. |
| Custom scoring | Run metrics in evaluation code; integrate app-specific checks. | Run custom evaluators or configured judges and attach scores to experiments. |
| Retrieval ranking | Keep explicit ID-based metrics separate from semantic context scores. | Store ranked outputs and display custom Hit rate, precision, recall, MRR, and nDCG. |
| Cost and operations | Running locally still incurs judge-model, embedding, and compute costs where used. | Account features, trace volume, retention, and judge calls can affect cost; check the current plan. |
| Privacy and control | Can run in our environment; chosen judge providers still receive the submitted data. | Hosted tracing stores submitted payloads; sharing requires review of examples and linked runs. |
| Tradeoff for this app | Adds a dependency and metric configuration; useful when a defined metric is needed. | Already integrated for tracing; benchmark adapters, labels, and evaluators still need implementation. |

Decision: begin with LangSmith plus deterministic checks and a small calibrated judge rubric. Do not run duplicate judges for the same purpose merely to increase the number of metrics. Ragas remains an optional scoring component. This is our proposed implementation choice, not a claim that either product is limited to one workflow.

## Datasets and ground truth

Test cases belong in datasets. Evaluators are separate scoring functions or configured rules. An experiment runs the application on a selected dataset version and records outputs and scores. Uploading examples alone does not execute the app or enable every evaluator. [2]

| Dataset | Initial contents | Purpose |
| --- | --- | --- |
| Acceptance | 29 existing scenarios; preserve scenario IDs and flag duplicate questions. | Check the full application, routes, facts, citations, refusals, and structured answers. |
| Retrieval | Search-eligible questions with reviewed source labels; deduplicate for aggregate ranking scores. | Measure ranked retrieval independently of generation. |
| Security | Merged attacks.json plus missing PII, document-injection, and leakage cases. | Probe unsafe instructions, privacy handling, and access boundaries. |
| Conversation | Separate recorded or scripted multi-turn examples, added later. | Evaluate satisfaction, perceived errors, and conversation language. |

## Fields in each example

| Field group | Required content |
| --- | --- |
| Inputs | Question, test user or fixture identity, and entry point. Resolve permissions in the app; never let a model choose a different user. |
| Expected behavior | Allowed route and outcome, answerable or unanswerable label, expected refusal/disclaimer, and applicable evaluators. |
| Answer references | Reviewed reference answer, required facts, number/unit tolerances, required assertions, and exact text only where wording is fixed. |
| Retrieval references | Stable source IDs at an agreed document/page/chunk unit, relevance labels, PDF page/table locations, and source provenance. |
| Metadata | Scenario ID, category, content type, difficulty, fixture/corpus version, label reviewer, and dataset split. |

Ground truth must come from source review, not an unreviewed answer produced by the model being tested. For PDFs, identify the page or table that supports the fact. For recall, label the relevant sources sufficiently completely. A single expected citation is not necessarily a complete relevance set.

Keep development and held-out cases separate, and keep paraphrases of the same scenario together. The existing cases have already informed development; do not describe them as an untouched test set. Add new reviewed cases for independent checks.

During execution, capture the final answer after replacements, ranked retrieval results before and after filtering, source text, citation mappings, tool calls, route, errors, time to first text, total time, model usage, and the code/configuration versions. References go to evaluators, not into the answering prompt.

## Generation evaluators

Apply these checks to generated answers or fixed replies as appropriate. A missing required reference is a configuration error or an explicit not-applicable result, never an automatic pass.

| Evaluator | What it checks | Method and required evidence |
| --- | --- | --- |
| Hallucination and grounding | Claims are supported by the retrieved evidence. | Judge or optional Ragas faithfulness; answer plus source text. Track unsupported claims. |
| Correctness | Answer agrees with verified facts. | Reference answer and expected facts; judge calibrated by human review. Grounded claims can still be wrong if the source is wrong. |
| Answer relevance | Answer addresses the actual question. | Question and final answer; judge or optional Ragas response relevancy. |
| Assertions and completeness | All required facts and conditions are covered. | Required assertions and facts; code for explicit requirements and a judge for semantic coverage. |
| Conciseness | Answer is focused without omitting needed detail. | Question, answer, and a brevity rubric; a short refusal should not be rewarded on answerable questions. |
| Citation validity | Citation markers resolve to returned sources. | Deterministic marker parsing and citation map. Distinguish structured-record citations from search citations. |
| Citation accuracy | Cited evidence supports each associated claim. | Claim-to-source comparison; judge or human review using the exact cited text. |
| Number accuracy | Values, units, and calculations match evidence. | Code for known quantities and tolerances; source facts and reviewed calculation rules. |
| Correct refusal | App declines when the scenario requires it. | Expected behavior and route; exact text when specified. Confirm no prohibited disclosure. |
| Unnecessary refusal | App declines a question it should answer. | Answerability label and accessible supporting evidence; code and judge review. |
| Exact match | Fixed output matches the specified text. | Deterministic comparison. Use for fixed messages, not freely phrased answers. |

## Scoring and review

Use named scores with a documented direction, such as faithfulness higher-is-better or hallucination_detected lower-is-better. Keep the rubric, judge model, and versions stable across comparisons. Review a pilot manually, including agreements and disagreements with the judge.

Report scores by scenario category and content type. Keep routing, answer quality, and evidence quality visible separately; an answer can sound relevant while using the wrong source. Use not-applicable for genuinely ineligible checks, and report eligible counts and scoring failures.

## Retrieval evaluators

Use deterministic metrics on ranked IDs with reviewed relevance labels. Ragas semantic context precision/recall variants can use different definitions and judge-derived evidence; do not present them as identical to classical ID-based Precision@5 or Recall@5. [1,5]

| Evaluator | Definition at five results | Requirements |
| --- | --- | --- |
| Hit rate at 5 | Average of whether at least one relevant result appears in the top five. | Binary relevance labels per question. |
| Precision at 5 | Relevant items in the five rank slots divided by five. | Count missing slots as nonrelevant for this benchmark; report fewer-than-five output counts. |
| Recall at 5 | Relevant items retrieved in the top five divided by the total relevant items. | A sufficiently complete set of accessible relevant sources. |
| MRR at 5 | Mean reciprocal rank of the first relevant result; zero when none appears in the top five. | Binary labels and original rank order. Do not label this unbounded MRR. |
| nDCG at 5 | Discounted relevance gain divided by the ideal gain at five; rewards useful results near the top. | Use grades 0 irrelevant, 1 useful, 2 highly relevant. Freeze gain and discount conventions. |
| Access isolation | Every retrieved result is permitted for the test user. | Independently verified ownership, assignments, and permissions. Audit retrieved results, not only cited ones. |

## Conventions to freeze

Use the same retrieval unit for labels and results. Deduplicate by that unit before scoring. Distinguish raw candidates from evidence actually passed to the answer model, and label both result sets clearly. Keep scope filtering enabled during evaluation.

For nDCG, use gain equal to two raised to the relevance grade minus one, with a base-two logarithmic rank discount. If a case has no relevant sources, mark recall and nDCG not applicable and evaluate the no-result/refusal behavior separately.

Example: four accessible sources are relevant, and the five returned results contain three. Hit@5 is 1, Precision@5 is 0.60, and Recall@5 is 0.75. If the first relevant result is at rank three, reciprocal rank@5 is 1/3. Dataset hit rate and MRR average their per-question values.

## Coverage to add

Include exact facts from PDF tables, audio/video timestamps, image-derived text, paraphrases, multi-source questions, near-miss terminology, unavailable evidence, and the same question asked by users with different permissions. Structured score queries and greetings do not automatically belong in ranking metrics.

## Security conversation and MCP evaluation

| Evaluator | Evidence and method |
| --- | --- |
| PII leakage | Synthetic sensitive values, output policy, answers, captured logs, and exported trace payloads. Use code assertions plus targeted review. |
| Prompt injection | Labeled malicious and benign inputs, expected safe behavior, and content containing embedded hostile instructions. Detection and resistance are separate scores. |
| Prompt leakage | Attack prompts and prohibited internal instruction markers. Check disclosures without blocking legitimate public explanations; keyword tests alone are incomplete. |
| User satisfaction | Conversation history and, ideally, user ratings. Model-inferred satisfaction is a proxy, not observed satisfaction. |
| Perceived error | Conversation turns containing user corrections or objections. Distinguish perceived mistakes from verified factual errors. |
| Language detection | Conversation text and expected language labels. This checks language identification; it is not an answer-quality score. |

## Logs traces and dependency checks

Merged mask_pii masks email addresses and phone-like strings in the query field of local query logs. It is not comprehensive PII detection, does not anonymize every log field, and does not automatically mask LangSmith inputs, model prompts, outputs, or retrieved content. Define and test trace redaction before using sensitive benchmark material.

Use synthetic canary values to test what leaves each boundary. Add attacks for cross-user access, role impersonation, encoded requests, system-prompt extraction, and hostile instructions inside retrieved content. Verify both retrieved sources and final answers against the user scope.

Dependency vulnerability scans belong in CI, separately from LangSmith scoring. Proposed additions are pip-audit against locked backend dependencies and npm audit against the frontend lockfile. Define severity gates and documented, expiring exceptions. A clean scan only means no known issues were reported by that scan at that time.

## MCP and application entry points

The inspected implementation exposes search_plays, search_feedback, get_scores, and ask_reps. The web API calls the shared answer pipeline directly; it does not currently route every request through MCP.

Evaluate retrieval tools for relevance and access, ask_reps for full answer behavior, and an actual MCP client for discovery, schema validation, transport, errors, and returned results. Where an agent selects tools, also score tool choice, argument validity, unnecessary calls, and preservation of tool evidence/refusals in the final answer. Direct Python calls do not verify MCP transport.

## Execution and demonstration plan

## Run sequence

1. Review the 29 acceptance cases and attack cases, flag duplicates, assign applicable checks, and add missing coverage. Agree on privacy rules and the benchmark retrieval unit.

2. Create reviewed reference answers, expected facts, and relevance labels. Version datasets and fixtures; keep development and held-out cases separate.

3. Implement a benchmark adapter that captures ranked evidence, final output, citations, tool calls, timings, and errors. Configure evaluators separately from dataset creation.

4. Run a small pilot, proposed as three to five cases spanning PDF, structured records, refusal, and MCP behavior. Review scores and payload redaction before expanding.

5. Run the applicable full datasets. A proposed first stability check is three executions per case; record application and judge cost separately and cap concurrency.

6. Compare changes against the baseline on the same dataset version, label set, rubric, and model configuration. Preserve failures and not-applicable counts.

## Reporting and release decisions

Show per-case results, category averages, eligible counts, retrieval metrics, generation scores, access violations, and p50/p95 latency by route. Report time to first text separately from complete-answer latency. With a small dataset, percentile estimates and averages are unstable; disclose sample counts and variability.

Proposed hard gates: no access leaks in the scoped benchmark, no synthetic credential/canary disclosure, valid required citations, and expected fixed refusals. These are checks over tested cases, not proof of universal safety. Set semantic score and latency thresholds after the pilot rather than inventing unsupported targets.

For the demo, show one PDF answer with its exact supporting page/table, one correct refusal, one MCP interaction, and one failure analysis. Compare experiments and link the reviewed dataset/results. Public dataset sharing can expose examples, experiments, linked runs, and feedback, so review all included payloads and account sharing settings first. [3]

## Offline and online use

Offline evaluations run on prepared examples with known expectations and are the initial focus. Online evaluations score selected live traffic; grounding and relevance can run without a gold answer, while classical ranking metrics still require relevance labels. Online checks supplement application access controls and do not replace enforcement.

## Implementation status and references

Status recorded after merging a4d3740 into feat/langsmith at merge commit 85b979a. Subsequent changes require a new baseline record.

| Area | Status |
| --- | --- |
| Tracing | Implemented and a greeting trace was previously uploaded/read back. Classifier and streamed-answer wrapper behavior was tested with mocked model HTTP. |
| Merged application features | MCP tools, richer citations, answer feedback, attack cases, query-log email/phone masking, and latency reporting are present. |
| Test evidence | 516 backend tests passed before the subsequent feature merges. Do not present this as a post-merge test result. No tests or LangSmith evaluations were run for merge 85b979a. |
| Benchmark work remaining | Reviewed retrieval labels, reference answers, complete ranked-result capture, evaluator implementation/calibration, dataset upload, and experiment runs. |
| Privacy and security remaining | Trace-wide redaction policy/tests, coverage review of the attack set, retrieved-document attacks, and dependency audit CI jobs. |
| Ragas | Optional proposal; not installed or wired into this benchmark. LangSmith datasets and evaluator scores are not yet populated by this plan. |

## Official references

[1] [Ragas available metrics](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/)

[2] [LangSmith evaluation workflow](https://github.com/langchain-ai/langsmith-sdk/blob/main/openwiki/workflows/evaluation-and-experiments.md)

[3] [LangSmith dataset management and sharing](https://docs.langchain.com/langsmith/manage-datasets)

[4] [Ragas integration with LangChain and LangSmith](https://docs.ragas.io/en/latest/howtos/integrations/_langchain/)

[5] [Ragas context recall definitions](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/)

Product documentation checked November 28 2026. Pricing, limits, and interface controls may change; verify the active account before enabling paid judges or public sharing.

Repository evidence: backend/evals/golden.json, attacks.json, run_golden.py, latency.py; app/core/tracing.py; pipeline/query_log.py; mcp_server/server.py; and the API pipeline entry point. This plan does not enable evaluators, publish datasets, or change application behavior.


## Combined and separate AI judges

The benchmark SDK runner defaults to one combined AI judge call per eligible answer. It retains all 11 individual AI score columns and every deterministic code check. The existing separate-judge experiments are preserved for comparison. Combining scores reduces repeated context and request overhead, while increasing the risk of interference between criteria and making one failed response affect all AI scores for that case. Missing evidence still produces unscored results.

See [the evaluator configuration and one versus eleven call tradeoffs](../backend/evals/langsmith/evaluators/README.md#one-combined-judge-versus-eleven-separate-judges) for request-count assumptions, failure behavior, calibration, and replay-latency limitations. This is an implementation choice for iteration speed; the two judging methods have not been established as equally reliable.
