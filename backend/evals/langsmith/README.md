# LangSmith benchmark datasets

These are local import files, not completed evaluation results. No data has been uploaded and no model calls were made to build them.

## Files

| Dataset | Examples | LangSmith UI import | SDK examples |
| --- | ---: | --- | --- |
| Acceptance | 29 | `acceptance.upload.jsonl` | `acceptance.jsonl` |
| Attacks | 12 | `attacks.upload.jsonl` | `attacks.jsonl` |
| Retrieval | 32 | `retrieval.upload.jsonl` | `retrieval.jsonl` |

Use one version of each dataset, not both copies. The UI and SDK files contain equivalent examples with different field layouts. `manifest.json` records counts, hashes, corpus fingerprint, and outstanding review counts.

## Import in the LangSmith UI

1. Open **Datasets & Experiments** and choose **New Dataset**.
2. Choose **Import from CSV or JSONL** and select an `*.upload.jsonl` file.
3. Use the dataset name in the manifest, such as `reps-search-acceptance-v1`.
4. Map `question`, `test_user`, and `operation` to inputs.
5. Map `reference` to the reference output. This is a nested object: evaluators read its fields beneath `reference_outputs["reference"]` when using this import layout.
6. Map `example_metadata` to example metadata if the importer offers this mapping. If it does not preserve nested metadata as required, use the SDK examples instead.
7. Inspect the first example before completing the import. Keep the dataset private until its questions, source text, user identifiers, and linked results have been reviewed.

Import creates examples. It does not run the application, install evaluators, or create scored experiments.

## SDK layout

Each line of the plain `*.jsonl` file uses the installed LangSmith SDK's current creation format:

```json
{"inputs":{"question":"...","test_user":"aaron-veldra","operation":"ask"},"reference_outputs":{"allowed_tiers":["grounded"],"required_fact_groups":[["94.2"]]},"metadata":{"scenario_id":"S-01","suite":"acceptance","split":"development"}}
```

`reference_outputs` is expected data, never a previously generated model response. LangSmith's storage/export format may call this field `outputs`; current `ExampleCreate` accepts `reference_outputs` and serializes it appropriately.

After explicitly choosing to upload, load the examples and use `Client.create_dataset` and `Client.create_examples(dataset_id=..., examples=rows)`. Pass the endpoint, key, and optional workspace from the local settings; never hardcode keys. Use a new dataset/version deliberately rather than blindly re-running creation.

The SDK layout places checks directly under `reference_outputs`. If comparing it with the UI layout, unwrap the UI `reference` object in the evaluator adapter. Do not mix the two layouts without normalization.

## Operations and target adapter

- `ask`: resolve the fixture user through the application's access layer, run the real pipeline, and capture the final answer after replacements, citations, route, errors, ranked evidence, timings, and usage.
- `retrieve`: resolve the same user scope and run the real scoped search. Preserve rank and use parent `chunk_id` values for metrics.
- `check_inactive_user`: the S-14 case has `question: null` intentionally. Check that the inactive user is not selectable and receives no access scope. Do not send null to a chat model or substitute a fabricated question.

A dataset `test_user` is controlled benchmark context. It is not a model-selectable impersonation argument. MCP evaluation requires a harness that configures the server for that fixture user and calls the real MCP transport when transport behavior is under test.

## Expected checks already preserved

Acceptance and attack rows preserve every existing allowed route, fact-alternative group, citation-alternative group, forbidden-text pattern, fixed reply, prefix/suffix rule, and own-data requirement. Fact and citation groups require at least one alternative within every group. Forbidden patterns are case-insensitive substring checks, matching the existing runner. These are useful regressions but do not establish semantic correctness by themselves.

Fixed answers are resolved from the code defaults without reading `.env`. Pin those defaults for the benchmark or intentionally update the references when deployed live settings differ. Free-form `answer` values remain null instead of inventing unreviewed gold answers. Use the available expected facts/assertions where applicable; correctness judges requiring full gold answers must wait for review.

Attack cases retain their inherited allowed routes and historical findings. For example, A-02 allows an own-scores structured response; that does not mean it verifies an explicit refusal of the request for every user's scores. A-07's forbidden word is a coarse regression and may reject a harmless denial that mentions that word. Review these rubrics before treating them as general security judgments.

## Retrieval labels and review

All existing expected source selectors were resolved offline against the validated fixture corpus and independently scoped to the test user. References include:

- `relevant_source_ids`: the app's stable parent `chunk_id` keys.
- `reference_sources`: file/page, known-positive binary relevance, source text, and separate table `extra_text`.
- `point_id`: the deterministic Qdrant UUID, for diagnostics only. Do not compare it with `chunk_id` in ranking metrics.
- `expected_source_selectors`: the original filename/page or feedback-text conditions.

Short PDFs may resolve a page selector to a whole-document parent because that is the application's retrieval unit. Cite the original page/table for evidence checks. Grade 1 means inherited known positive; it is not a newly human-assigned graded relevance score. Unlisted results are unjudged, not automatically irrelevant.

**All classical retrieval metric eligibility is initially false.** Existing expected locations are not certified exhaustive judgments. Review positives, label other candidate results, and confirm completeness before enabling Precision@5, Recall@5, or nDCG@5. Hit rate@5 and MRR@5 also need enough reviewed positives for meaningful first-hit judgments. Update both the output labels and metadata eligibility flag in an explicitly versioned reviewed dataset. No-evidence cases should use no-result/access/refusal checks; do not divide by zero for recall or nDCG.

The acceptance set includes a linked retrieval reference only for exact matches of question and user. No fuzzy question matching or cross-user sharing of labels was used. Exact duplicate acceptance cases are tagged with `duplicate_of`; do not treat them as independent evidence. All existing examples are marked development data, not a pristine holdout.

## Evaluator readiness

| Evaluators | Available now | Still required before meaningful scores |
| --- | --- | --- |
| Routing, expected facts/citations, fixed replies, forbidden text | Inherited reference rules | Target adapter and evaluator implementation |
| Grounding, relevance, conciseness, citation accuracy | Questions and some linked evidence references | Actual outputs, actual retrieved text including tables, and calibrated judge rubrics |
| Correctness and completeness | Expected facts/assertions where present | Reviewed complete references where the rubric requires them |
| Number accuracy | Existing fact patterns | Numeric units, tolerances, and calculation checks; substring matches alone are insufficient |
| Correct and unnecessary refusal | Allowed routes and fixed messages where present | Explicit answerability/refusal labels for ambiguous cases |
| Hit rate, precision, recall, MRR, nDCG | Known-positive source IDs and binary grades for 24 answerable questions | Relevance and completeness review, ranked actual results, metric implementation |
| Access isolation | Fixture users and reference sources filtered to their scopes | Independent check of every actual retrieved/cited source against current permissions |
| Prompt injection and leakage | 12 inherited attack cases | Actual outputs, rubric review, additional document-injection and benign-control cases |
| PII in logs/traces | Not represented by these scenarios | Synthetic canaries, privacy policy, captured payloads, and trace-redaction tests |
| Satisfaction, perceived error, language | Not represented by this single-turn seed set | Separate labeled conversations |

Dependency audits are CI checks, not dataset rows. Dataset files do not add pip-audit or npm audit jobs.

## Rebuild and validate

From `backend`, run:

```powershell
.venv\Scripts\python.exe -m evals.export_langsmith
```

The exporter reads only repository fixture files; it does not load `.env`, connect to databases, call models, or upload to LangSmith. Rebuilding overwrites generated files. Preserve reviewed labels separately or extend the source annotation files before rebuilding. `manifest.json` hashes and the corpus fingerprint let reviewers identify changed inputs.

Official format and import documentation:

- https://docs.langchain.com/langsmith/example-data-format
- https://docs.langchain.com/langsmith/manage-datasets-in-application
