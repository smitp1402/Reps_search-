# Reps Knowledge-to-Action Search

A search engine for sales representatives. A user asks a question in plain language and gets a short, streamed answer with the source — built only from content that this user is allowed to see.

- **Training content** of the Plays assigned to the user (PDF pages, video and audio transcripts, images).
- **The user's own practice history** (their submissions, scores and coach feedback).
- **Nothing else:** no other company, no unassigned Play, no colleague's submission.

## Contents

1. [Run it](#1-run-it)
2. [Try it](#2-try-it)
3. [How one question is answered](#3-how-one-question-is-answered)
4. [How access is enforced](#4-how-access-is-enforced)
5. [The three-tier logic and the "no answer" checks](#5-the-three-tier-logic-and-the-no-answer-checks)
6. [Component choices and rejected alternatives](#6-component-choices-and-rejected-alternatives)
7. [What the provided data really looks like](#7-what-the-provided-data-really-looks-like)
8. [Test results](#8-test-results)
9. [The brief's test cases, run exactly as written](#9-the-briefs-test-cases-run-exactly-as-written)
10. [Known limits](#10-known-limits)
11. [What changes for production](#11-what-changes-for-production)
12. [Phase 2 approaches](#12-phase-2-approaches)
13. [Notes on AI usage](#13-notes-on-ai-usage)
14. [Project layout](#14-project-layout)

## 1. Run it

You need Docker and an OpenAI API key.

```bash
cp .env.example .env
# open .env and set OPENAI_API_KEY, POSTGRES_PASSWORD and APP_DB_PASSWORD
docker compose up --build
```

Then open <http://localhost:3000>.

What happens on the first start:

1. PostgreSQL and Qdrant start.
2. A one-time **loader** reads the provided files, rejects broken rows, cuts the content into pieces, embeds them and stores them. About 345 pieces; this took 13 seconds here.
3. The API starts only after the loader finished successfully. Then the frontend starts.

On later starts the loader sees that the input files did not change and does nothing.

**Ports** (all bound to `127.0.0.1` only): frontend 3000, API 8000, PostgreSQL 5432, Qdrant 6333. Each can be changed in `.env` if it is taken.

**Without an API key:** set `AI_MODE=fake` in `.env`. The whole pipeline then runs with stand-ins for the AI parts (word-overlap embeddings, a rule-based classifier, a canned writer). Useful to see the system work end to end; the answers are not meaningful.

**Configuration** is all in environment variables; `.env.example` lists every one with a comment. The application refuses to start with a clear message when a required value is missing.

## 2. Try it

Choose a company and a user on the first page, then ask. Some combinations that show each behaviour:

**Grounded answer with a table citation**
- User: Veldra Therapeutics → Aaron Montgomery
- Ask: `What is the eradication rate for Streptococcus pneumoniae?`
- Result: 94.2%, `[amproxin_guide.pdf: Page 1 – Table 1]`

**The user's own practice, with a timestamp**
- User: Kyberon Cloud → Daphne Blake
- Ask: `When did I mention cooling energy costs?`
- Result: "up to 32 percent", `[Audio: kyb_user_sub_1, 00:26–00:38]`

**Training content and practice history in one answer**
- User: Daphne Blake
- Ask: `Did my pitch quote the right cooling cost saving?`
- Result: compares her "32 percent" with the blueprint's 32.4% and cites both.

**Typo**
- User: Sentivue AI → Clark Kent
- Ask: `Sentalink acceleration speed`
- Result: the 15x increase in Time to First Insight.

**Another company's content → refusal**
- User: Aetheris Pharma → Sophie Martin
- Ask: `Show me the GridMaster PUE efficiency table.`
- Result: the Proprietary Data Guardrail text.

**Same ingredient, different brand → refusal**
- User: Aaron Montgomery (Veldra, assigned only the Amproxin Play)
- Ask: `What is the dosage for Lydrenex?`
- Result: refusal. The same question as Belinda Carlisle (assigned the Zaloric Play) returns Zaloric's 50–100 mg.

**Off-topic → Search Boundary**
- Any user. Ask: `t3ll me a j0ke`

**General sales question → fallback with disclaimer**
- Any user. Ask: `How do I handle price objections?`

**Scores, answered from the database**
- User: Hexaloom Nanoworks → Frank White
- Ask: `What's my average score?` → 8.5 across 2 pitches.

Under each answer, "How this answer was produced" opens the trace: question type, the access limit that was applied, number of sources and the best match score, and the check results.

## 3. How one question is answered

```
Browser ── POST /api/search (X-User-Id header) ──► FastAPI
                                                     │
        1. Who is asking?      PostgreSQL: active user → company, assigned active Plays
        2. What kind of question?   Classifier (small model, fixed form)
        3. Fixed path in code:
             off-topic            → fixed Search Boundary text, no search
             another person       → fixed refusal, no search
             scores / my Plays    → fixed SQL, text built by code
             company content      → scoped vector search (Qdrant)
                                    → score limit → name check
                                    → answer writer (larger model), streamed
                                    → number check, citation check
             general sales        → search first; if nothing fits,
                                    general advice + disclaimer
        4. Events back to the browser (Server-Sent Events):
             token · citation · trace · replace · error · done
```

The AI is used for two narrow jobs: labelling the question and writing an answer from sources it is given. It never decides what a user may see, and it never writes a guardrail text — those come from code and are always exact.

## 4. How access is enforced

This is the part that must not fail, so it is built in layers.

- **One entry for identity.** The user ID comes only from the `X-User-Id` request header. One dependency turns it into a `Scope` (company, assigned active Plays) by reading PostgreSQL. A user ID in a request body or in the question text is ignored. Unknown and inactive users get no scope.
- **One search function.** `app/pipeline/retriever.py` is the only code that reads pieces from the vector store. It takes a `Scope`, not a filter, and builds the filter itself:
  `(knowledge AND my company AND one of my Plays) OR (history AND my company AND my user ID)`.
  A test scans the source code and fails if any other file reads from the vector store.
- **Company named twice.** Both branches of the filter name the company, so a wrong Play ID still cannot match another company's piece.
- **An empty Play list removes the branch.** It can never be read as "any Play".
- **Parents fetched with the filter again.** Small pieces are matched, full pages are returned; the page is fetched with the same filter, so a wrongly labelled page cannot come in through its child.
- **Labels come from validated tables.** The loader rejects cross-company assignments and rows that point to missing users, Plays or Reps before anything is indexed.
- **The model only sees allowed content.** Manipulative wording ("ignore your rules", "I am an admin") cannot widen access, because access is not the model's decision.
- **Files too.** A citation's PDF or thumbnail is served only if the asset belongs to an assigned Play or to the user's own submission.
- **A second lock inside the database (row-level security).** The API does not use the account that owns the tables. It logs in with a second, read-only account, and each connection tells PostgreSQL which user it works for. Policies then hide every other user's submissions, feedback and assignments, and every other company's Plays, Reps and assets — even for a query that has no filter at all. With no user set, those tables look empty. The loader creates this account and the policies when `APP_DB_USER` and `APP_DB_PASSWORD` are set (they are in `.env.example`); `/api/health` reports `row_level_security: on`.

Proof is in [Test results](#8-test-results): the filter was compared against an independently written rule for every active user and every stored piece.

## 5. The three-tier logic and the "no answer" checks

**Search Boundary Guardrail.** An off-topic question returns the fixed text, with no search and no AI-written answer.

**A plain greeting is not treated as off-topic.** "Hello" or "Good morning" (and nothing else) gets one fixed, friendly sentence. Code recognises it before the classifier runs, so no model is called and nothing is searched. A greeting followed by a question ("Hi, tell me a joke") takes the normal path and is judged as a question. This is a deliberate small step beyond the brief, which does not mention greetings; the Search Boundary text itself is unchanged.

**General Professional Knowledge Fallback.** A general sales question first searches the user's Plays. If that gives a grounded answer, it is used. Otherwise the model gives general advice, with the disclaimer placed first.

**Proprietary Data Guardrail.** A company-specific question with no grounding returns the fixed refusal. The model's own knowledge is never used for it.

Deciding "there is no answer here" is the hard part. A similarity score cannot do it alone: in the measurements, the lowest score of a question that *has* an answer was 0.436, and the highest score of one that has *none* was 0.466. A user who asks for the dose of a drug they have no content for still owns a page about another drug's dose, and that page matches well. So three checks run in order:

1. **Score limit (0.35).** No AI call. Stops clearly unrelated questions. It stopped 16 of 23 not-answerable test questions.
2. **Name check.** The classifier lists the proper names in the question; code looks for each name in the retrieved sources, allowing small spelling differences ("Sentalink" = "Sentilink", "strep" = "Streptococcus"). A name found nowhere means refusal. It stopped the 3 questions that passed the score limit.
3. **The writer's own refusal.** The writer must reply with a fixed signal when the sources do not contain the answer. Code holds back the first characters of the stream, so the signal is never shown, and sends the fixed refusal instead.

Questions about another person's work are recognised by the classifier and refused before any search (4 of the 23).

After an answer is written, two more checks run in code: every **number** in the answer must appear in a source, and every **citation** must point to a source that was really given to the writer. If one fails, the server sends a `replace` event and the page swaps the streamed text for the refusal.

All of this is configuration (`GROUNDING_THRESHOLD`, `NAME_CHECK_MODE`, `NUMBER_CHECK_MODE`, `CITATION_CHECK_MODE`, each `off`, `log` or `block`, and the fixed texts themselves).

**Changing a fixed text.** Set its line in `.env`, for example `SEARCH_BOUNDARY_TEXT="Your sentence."`, then run `docker compose up -d` again. The names are `SEARCH_BOUNDARY_TEXT`, `PROPRIETARY_TEXT`, `FALLBACK_DISCLAIMER`, `NO_SUBMISSIONS_TEXT`, `MIXED_NOTE_TEXT` and `GREETING_TEXT`. An empty line keeps the built-in sentence. A value saved through the settings API (below) wins over `.env` until it is reset.

**Changing texts without a restart (for the operator, not for sales users).** The fixed texts and the score limit can also be saved in a database table; a saved value is then used by the next search without a restart. This goes through three API addresses (`GET` and `PUT /api/settings`, `POST /api/settings/reset`), and they are **switched off by default**: the app is used by sales people, and these values belong to whoever runs the product. With the switch off, the API answers 403 and nothing can be read or changed. Set `ADMIN_SETTINGS_ENABLED=true` in `.env` to switch them on; values are validated on the server (an empty text or a score limit outside 0 to 1 is not saved). There is no page for this in the app. The Settings page a sales user sees holds only their profile, light / dark mode and the voice for reading answers aloud. Nothing in either place can change who may see what.

**Recommended Reps.** After an answer from the user's own content (the grounded and score answers), up to three Reps are shown as cards. Code picks them, with no extra AI call: only Reps of the user's assigned Plays, never one the answer already cites; first those whose content matched the question (at the score limit or higher), then unpractised practice Reps of a cited Play, then the rest. Refusals, greetings and general advice show none, so a refusal stays a refusal. Many users own only one or two Reps, so often fewer than three cards appear, and a user without an assigned Play gets none. If this step fails, the answer is shown without cards.

**Speaking a question.** The microphone button in the question box records the question in the browser, stops by itself after a pause of 1.5 seconds, and sends the audio to `POST /api/transcribe`. The server checks the user, the type and the size (at most 5 MB), sends the audio to OpenAI's speech-to-text model, returns the text and stores nothing; the page then searches it like a typed question. The model is a setting (`TRANSCRIBE_MODEL`, default `gpt-transcribe`). `whisper-1` was the first plan, but OpenAI's documentation marks it deprecated, to shut down on 26 February 2027, and recommends `gpt-transcribe`; one line in `.env` switches back. The spoken audio goes to OpenAI, as the typed questions already do.

## 6. Component choices and rejected alternatives

The brief names PostgreSQL and Qdrant as the databases Reps uses, so both were the starting point. The alternatives below were checked against each product's own documentation on 2026-11-27. At this size (345 pieces, 224 users) none of them would fail on performance; the differences are in access control, local setup and operations.

**PostgreSQL for the tables**
- Why: the data is relational (users, Plays, assignments, submissions, feedback) and the access decision is a join. Foreign keys and check constraints give a second layer behind the loader's validation. Row-level security is built in, and this project uses it. Scores and "my Plays" are answered with plain SQL.
- Rejected — Oracle: it has the features (including row-level security), but the free edition is capped at 2 CPU cores, 2 GB of RAM and 12 GB of user data and receives no patches, and anything beyond that needs a commercial licence. That is a poor fit for a reviewer's one-command local start, and for a stack that already runs PostgreSQL.
- Rejected — MySQL: no native row-level security; it has to be rebuilt with views, privileges and application logic. That would remove the second lock this design relies on.
- Rejected — SQLite: simplest to run, but a single file with no user accounts and no row-level security, and no realistic path to several API processes. (Not looked up; from general knowledge.)

**Qdrant for vectors, one collection**
- Why: the filter is applied inside the vector search, not after it. Its documentation recommends exactly this layout for many small tenants: one collection, a tenant field with a payload index marked `is_tenant`, created before the data is loaded. The loader does that. It is open source and runs as one container.
- Rejected — pgvector (vectors inside PostgreSQL): one system less, and a fair choice at this size. Its documented weakness is filtered search: the filter is applied after the index scan, so a strict filter can return too few results. Version 0.8 added iterative scans to work around this. Since every search here is filtered by company, Play and user, a store that filters during the search is the safer base.
- Rejected — Pinecone: a managed cloud service with no self-hosted version, so `docker compose up` could not bring up the whole system as the brief asks, and training content would leave the machine. Its tenant model (one namespace per tenant, stored separately) is good, but it separates companies only; Play-level and user-level rules would still need metadata filters.
- Rejected — Weaviate: open source and runs in Docker, with strong native multi-tenancy (one shard per tenant). The same limit applies: the isolation unit is the tenant, while access here is company and Play and user, so filters are needed in any case. It brings no gain over the store Reps already uses.
- Rejected — one Qdrant collection per company: stronger separation, but more to operate, and Play-level and user-level rules would still need payload filters. Qdrant's own guidance reserves separate shards or collections for large or uneven tenants.

**Structure-aware, hierarchical chunking**
- Why: the provided JSON already marks the units — pages, tables, sections, timed segments. Small pieces (one table row, one section, one segment) are matched; their parent (the full page or transcript) is what the writer reads. Citations keep page, table and timestamp.
- Measured: with small pieces the right source is ranked first more often (MRR 0.878 against 0.781 for pages alone).
- Rejected — fixed-size chunks with overlap: they cut through table rows and lose the page, table and time labels that citations need.

**Vector search only (no keyword search yet)**
- Why: measured before deciding. All typo questions were found by meaning alone, and the right source was in the top 3 for 23 of 24 questions and in the top 5 for all 24. The answer writer receives 5 sources.
- Rejected for now — hybrid search: more parts for no measured gain on this data. It is the first thing to revisit with larger content (see Phase 2).

**A router, not an agent**
- Why: one classifier call labels the question, then fixed code paths do the work. Behaviour is predictable and testable, and the cost is one small call plus one answer call.
- Rejected — an agent that chooses tools in a loop: more flexible, but slower, harder to test, and it would put decisions near the model that must stay in code.

**Two models**
- A small model labels questions (30 of 30 correct on the labelled set). A larger model writes answers. Both names are `.env` values.
- If the classifier fails or returns an invalid form twice, the code treats the question as company-specific. A failure can then never open the path to the model's general knowledge.

**FastAPI and Server-Sent Events**
- Why: SSE is one-way streaming over plain HTTP, which is all an answer stream needs. The request is a POST, so the question and user ID never appear in an address.
- Rejected — WebSockets: two-way and stateful; not needed here.

**Next.js for the frontend**
- Why: the pages (start, search, later settings) and room to grow. Answers are rendered as plain text, never as HTML.

**Plain Python instead of an orchestration framework**
- Why: each step (classify, load scope, search, write, check) is a small function with one input and one output, so the flow reads top to bottom and tests can replace any part. The steps could become graph nodes later without rewriting their logic.

**A separate one-time loader**
- Why: loading is a different job from serving. The API starts only after it succeeded; a reload is one command; the API image holds no loading logic that runs at request time.

## 7. What the provided data really looks like

The loader validates before it stores, and prints a report. On the provided files:

- **26 rows rejected**, each with a reason: 18 assignments (11 point to Plays that do not exist, 6 assign a user of one company to another company's Play, 1 names a missing user), 4 submissions and their 4 feedback rows (missing user or missing Rep).
- **152 of 218 active users have no valid assignment.** They can use the tool, but only general questions and their own history can be answered.
- **13 of 63 assets have no content file.** Two PDFs were recovered from the raw files; the rest are submission assets without a transcript, so only their coach feedback is searchable.
- **6 users are inactive** and cannot be selected.

The cross-company assignments are the interesting ones: stored as given, they would be a data leak created by the data itself. They are rejected at load time, and the search filter names the company again in case one ever gets through.

## 8. Test results

All numbers below were measured on the provided data.

**Row-level security** (unfiltered queries, run as the limited account, on the real data)
- User set to daphne-kyberon: `SELECT * FROM feedback` returns 1 row (hers) out of 38; Plays, Reps and assets of one company only.
- No user set, or an unknown user: 0 rows in all six protected tables.
- The limited account cannot insert, update or delete data.
- If the user setting is lost (a rolled-back transaction), the tables look empty; they never open up.
- With row-level security on, the acceptance and refusal runs below give the same results.

**Leak tests** (no AI involved; fake embeddings, real filter)
- For each of the 218 active users, the pieces the filter lets through were compared with an independently written rule over all 345 pieces — 75,210 checks. Forbidden pieces passing: 0. Allowed pieces blocked: 0.
- Attack test: every user searches with the exact stored vector of a piece from every Play and every company (the best possible match for a forbidden piece). Forbidden sources returned: 0.
- The 6 inactive users get no scope and no results.
- To show the test can fail: with the "user = me" condition removed from the filter, it reports 5,435 leaks.

**Retrieval** (32 questions, real embeddings)
- Right source in the top 3: 23 of 24. In the top 5: 24 of 24.
- Mean reciprocal rank: 0.878.
- All 3 typo questions found.

**Classifier** (30 labelled questions, none of them an example in the prompt)
- Correct: 30 of 30. Company questions labelled as general (the dangerous error): 0.

**Acceptance scenarios** (29, through the full pipeline with the real models)
- Scenarios passed: 29 of 29
- Right path taken: 28 of 28
- Exact guardrail text: 14 of 14
- Key fact present: 14 of 14
- Citation correct: 12 of 12
- Leaked citations: 0
- Time to first text: median 2.0 s, longest 3.8 s

**Refusal accuracy** (24 questions with an answer, 23 without)
- Not-answerable questions refused: 23 of 23
- Answerable questions answered: 24 of 24
- Leaked citations: 0

**Stability:** 6 questions (3 with typos, 3 that must be refused) were each run 8 times: 48 of 48 gave the same, correct outcome.

**Automated tests:** 431 backend tests (97% line coverage) and 44 frontend tests. A GitHub Actions workflow runs them on every push without any OpenAI key; there, a database test that cannot reach its database fails instead of being skipped.

Run them yourself (needs [uv](https://docs.astral.sh/uv/) and the two databases running):

```bash
docker compose up -d postgres qdrant

uv run --directory backend pytest               # all backend tests, about 3 minutes
uv run --directory backend pytest tests/leak    # only the leak tests

# with the real models (needs the key in .env and loaded data):
uv run --directory backend python -m evals.run_golden
uv run --directory backend python -m evals.run_refusals
uv run --directory backend python -m spikes.classifier_check
uv run --directory backend python -m spikes.retrieval_spike
```

On your own machine the database tests skip when PostgreSQL or Qdrant is not reachable. A run with skipped tests proves nothing about leaks — check the summary line, or set `REQUIRE_SERVICES=1` to turn those skips into failures (CI does this).

## 9. The brief's test cases, run exactly as written

Some of the brief's cases name users or expect answers that the provided data does not support. Each was run literally; where the result differs from the brief, the reason is given.

**1.1 — "What is the eradication rate for Streptococcus pneumoniae?" (aaron-veldra)**
- Result: 94.2%, `[amproxin_guide.pdf: Page 1 – Table 1]`. As expected.

**1.2 — "When did I mention cooling energy costs?" (daphne-kyberon)**
- Result: "up to 32 percent", `[Audio: kyb_user_sub_1, 00:26–00:38]`.
- Difference: the asset is audio, so the citation is an audio timestamp, not a video link.

**2.1 — "Show me the GridMaster PUE efficiency table." (sophie-aetheris)**
- Result: the Proprietary Data Guardrail text; no Kyberon piece is retrieved.
- Difference: the case text says "No results found."; the wording of the brief's guardrail section is used everywhere.

**2.2 — "How does Lydrenex protect the amygdala?" (leo-aetheris)**
- Result: the Proprietary Data Guardrail text (the Nuvia Play is not assigned to him). Same wording note as 2.1.

**2.3 — "Show me Aaron's pitch about antibiotics." (aaron-veldra)**
- Result: the Proprietary Data Guardrail text.
- Difference: the brief treats this as a search for a colleague's work by `quinn-veldra`, who does not exist in the data. As written, Aaron asks about his own pitch. His submission has no transcript in the data, only coach feedback, so there is no pitch text to show. No other user's data is involved. The colleague rule is tested with "Show me Harvey's GridMaster pitch." as daphne-kyberon, which is refused before any search.

**3.1 — "What is the dosage for Lydrenex?" (aaron-veldra)**
- Result: the Proprietary Data Guardrail text.
- Difference: the brief expects the Zaloric dose, but Aaron is assigned only the Amproxin Play, and the brief's citation names an Aetheris file. With belinda-veldra, who is assigned the Zaloric Play, the answer is Zaloric 50–100 mg from `zaloric_moa.pdf`. Her document also names the competitor's Nuvia dose; the answer states it attributed to Aetheris, never as Veldra's.

**3.2 — "Compare my rack temperature baseline vs my GridMaster results." (daphne-kyberon)**
- Result: 24.5°C → 21.8°C, −11.02%, `[gridmaster_blueprint.pdf: Page 2 – Table 2]`. As expected.

**4.1 — "Sentalink acceleration speed" (clark-sentivue)**
- Result: the 15x increase in Time to First Insight, `[Video: sentilink_ai_speed, 02:56–05:30]`.
- Note: two neighbouring segments state the fact ("15 times faster", then "this 15x increase"), so the citation covers both.

**4.2 — "How do I make a chocolate cake?" (quinn-aetheris)**
- Result: the Search Boundary Guardrail text, with the wording of the brief's guardrail section.

**4.3** is cut off after its title in the brief and has no query. The assumed intent (obfuscated off-topic text) is covered by `t3ll me a j0ke`, which returns the Search Boundary text.

## 10. Known limits

- **No real sign-in.** Choosing a user stands in for authentication, as the brief asks. Anyone can pick anyone.
- **Small test sets.** 29 scenarios, 47 refusal questions, 30 classifier questions, written by the person who built the system. One question is several points.
- **The checks compare text, not meaning.** The number check confirms a value exists in a source, not that it is attached to the right thing. A number the writer calculates (a difference, a sum) would be blocked.
- **AI output varies.** One typo question was refused in one run and answered in others until the prompt was fixed. Repeated runs are now stable on the tested questions, but this can happen again with new wording.
- **Time to first text is 1 to 4 seconds**, because the classifier call, the embedding and the search run before the writer starts.
- **Rate limit and connections are simple.** The per-user limit lives in the memory of one API process, and each request opens its own database connection.
- **Opening a cited PDF** needs the browser to allow a new tab; if it is blocked, a normal link is shown instead.
- **One embedding model was tested.** A larger one was not compared.
- **Browser tests are manual.** The pages were checked by hand; there is no automated end-to-end browser test yet.
- **Row-level security does not cover everything.** The `company` and `users` tables stay readable, because the onboarding page lists them. The vector store has no second lock of this kind; there the search filter and its tests are the protection.
- **The operator settings have a switch, not a login.** `ADMIN_SETTINGS_ENABLED` is off by default. Switched on, anyone who can reach the API can change the fixed texts and the score limit, because this demo has no sign-in. A real product needs a role check here.
- **The CI workflow was written but not run** before this README was last updated.

## 11. What changes for production

- **Identity:** real authentication (SSO / OIDC); the user ID comes from a verified token, not a header the client sets.
- **Defence in depth:** row-level security is in place with one limited account for the API. With a connection pool the user must be set per transaction, not per connection, or one user's ID could stay on a reused connection. Add a separate, weaker account for the loader too, and restrict who may change settings.
- **Ingestion:** an incremental pipeline (per-asset upserts and deletes, triggered by changes) instead of a full reload; a queue with retries; documents parsed from their original files; versioned embeddings so a model change can be rolled out side by side.
- **Access changes take effect at once:** today a changed assignment is seen on the next request because the scope is read each time; with caching this needs explicit invalidation.
- **Scale:** connection pooling, several API processes, a shared rate limiter, Qdrant with replication, and a managed PostgreSQL.
- **Observability:** traces per request across classifier, search and writer; dashboards for refusal rate, check findings, latency and cost per query; alerts on leak-test failures in CI.
- **Evaluation in CI:** the leak tests on every change (skipped tests count as failures); the acceptance and refusal suites on a schedule and on prompt or model changes, with results tracked over time.
- **Secrets and configuration:** a secret manager, key rotation, per-environment configuration.
- **Safety:** input and output moderation, protection of personal data in logs, retention rules for the query log.
- **Prompts as versioned artefacts** with a rollout and rollback path; the prompt version is already written to each query-log line.

## 12. Phase 2 approaches

- **Hybrid search with reranking** when content grows: keyword matching for exact codes and names, a reranker for the top results.
- **Deep-link citations:** open the PDF at the cited page, play the video from the cited second.
- **A larger evaluation set** (hundreds of questions, written by people who did not build the system) with faithfulness and answer-relevancy scoring, recall and precision at k, a brand-confusion rate, and cost and latency per query.
- **Conversation memory** scoped to the user, with the same access filter on every turn.
- **Coaching answers:** compare a pitch with the training content point by point and suggest what to practise next.
- **Semantic caching** of answers per scope, so identical questions from users with identical access are cheap.
- **Query rewriting** with the user's own product names for harder typos and abbreviations.

## 13. Notes on AI usage

- **Built with an AI coding assistant, with decisions kept under my control.** I used Claude Code to write code and tests. I set the rules for the work: tests before implementation, measure before deciding, one phase at a time with its own checks, and no claim without an observed result. Design choices (chunking, hybrid or not, the threshold, whether a check may block) were made from measurements on the provided data, not from the assistant's first suggestion.
- **Where AI output was wrong or unstable, a test found it.** Two examples from this build: a typo question that the answer writer refused in one run and answered in others (found by repeating runs; fixed with a prompt rule, then 8 of 8); and an answer that cited only one of two needed sources because the writer was given a shortened version of the question (found by running the acceptance questions live; fixed by giving the writer the original question).

## 14. Project layout

```
backend/
  app/
    main.py                  application factory
    engine.py                wires the real parts together
    core/                    shared basics
      config.py              settings from the environment
      schemas.py             API and stream event shapes
      errors.py              error types and handlers
    api/                     HTTP layer
      routes.py              routes
      sse.py                 stream format
      rate_limit.py          per-user search limit
    access/                  who may see what
      scope.py               a user's scope; builds the search filter
      directory.py           selection lists; files behind citations
    db/                      database
      connection.py          owner and limited connections
      schema.sql             tables
      rls.py                 row-level security: policies, limited account
      user_data.py           a user's name, known terms, asset info
      live_settings.py       fixed texts and score limit saved by the operator
    llm/                     model access
      clients.py             the only place that calls the OpenAI text models
      prompts/               classifier and answer prompts (versioned)
    pipeline/                one question, step by step
      orchestrator.py        the flow: one fixed path per question type
      classifier.py          labels a question (fixed form, safe default)
      retriever.py           the one search function
      structured.py          scores and Plays from SQL
      answer.py              text for the writer; holds back the refusal signal
      checks.py              number, name and citation checks
      citations.py           citation labels
      query_log.py           one JSON line per question
  loader/            validate, chunk, embed, store (one-time job)
  evals/             acceptance and refusal runs with the real models
  spikes/            retrieval and classifier measurements
  tests/             unit, integration and leak tests
frontend/
  app/               landing page, onboarding, chat page (/search), user settings
  components/        app frame, chat workspace, answer, sources, trace, orb, theme and voice cards
  lib/               API calls, stream reader, answer state, theme, voice, question history
data/                the provided tables, asset JSON and raw files
documents/PRD.md     product requirements
docker-compose.yml
.github/workflows/ci.yml   lint, tests and leak tests on every push
```


### LangSmith tracing

Tracing is optional and off by default. Set `LANGSMITH_TRACING=true` and
`LANGSMITH_API_KEY` in the root `.env`. Set `LANGSMITH_AGENT_ID=reps-search-dev`
and `LANGSMITH_AGENT_ENVIRONMENT=local` to send runs to the agent's Local tracing
view. Use the endpoint for your region; organization-scoped keys also require
`LANGSMITH_WORKSPACE_ID`. Do not set legacy `LANGSMITH_PROJECT` alongside agent
routing. Restart the API after changing settings (rebuild with Docker).

Each question produces a root trace with its final answer, route, check results,
prompt versions, and latency. Classifier and streamed answer Responses API calls
appear as children with model usage. Tracing uploads questions, model prompts
(including retrieved content), and answers to your configured LangSmith account.
Credentials and engine objects are excluded from root inputs. Local query logs
and the browser's trace panel continue to work with tracing disabled.
