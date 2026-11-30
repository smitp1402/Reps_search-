# Reps Knowledge-to-Action Search — Project Plan

> Generated from PRD review on 2026-11-26 | PRD version: 0.3 | Plan status: Draft (planning snapshot; the README describes the final build) | Technical owner: Author (take-home candidate)
> Planning depth: Standard | Last revised: 2026-11-26

Each technical decision has an ID (D-01 to D-31); its options, evidence and trade-off are kept in a private decision log. The README summarizes the main choices, the rejected alternatives and the trade-offs.

Evidence labels used here: **Measured** (script run on the provided files), **Verified** (official docs, 2026-11-26), **Assumed** (not yet checked).

## 1. Product Overview

### Vision
A secure, multi-tenant generative search engine for sales reps at five companies. After picking a company and a user, a rep asks a question in plain language and gets a streamed, cited answer drawn only from their assigned Plays and their own practice submissions and coach feedback. It is a search engine, not a chat assistant: off-topic questions get a fixed refusal, general sales questions get a disclaimed answer, and company facts with no grounding are never guessed.

### Target Users
- **Sales rep:** wants exact facts from assigned content and a way to recall their own pitches and feedback.
- **Reviewer (Reps team):** wants to switch users quickly, run the scenarios, see why the engine answered or refused, and change a guardrail live.

### Key Outcomes
- Leak rate 0 across leak tests and the golden suite (NFR-01). Owner: Author. Source: brief.
- 20 of 20 golden scenarios pass, with exact guardrail text in 100% of refusal cases (FR-35). Owner: Author.
- One command (`docker compose up`) brings up the whole system on a clean machine (FR-30, NFR-05).
- Time to first token is measured and reported; no target set (NFR-06; the brief says performance is not the aim).

---

## 2. Requirements Summary

### Functional Requirements

Full text is in `PRD.md` §4. IDs, priorities and sources are unchanged. `User` = from the brief or the author; `Suggested` = AI-proposed and accepted by the author in review.

**Context**
- FR-01 · Must · company selector
- FR-02 · Must · user selector limited to the company
- FR-03 · Must · inactive users not selectable
- FR-04 · Should · header shows the user's Plays

**Ingestion**
- FR-05 · Must · tables to PostgreSQL; content split, embedded and stored in Qdrant with access tags and citation location
- FR-06 · Must · all formats searchable, location kept, single table row retrievable, typo tolerance, access tags
- FR-07 · Must · reject rows that would cause a leak
- FR-08 · Should · recover 2 raw PDFs, feedback-only for 8 transcript-less submissions, normalize status and columns
- FR-09 · Should · load report
- FR-48 · Should · loader accepts schema shapes and real shapes, flashcards, skip-and-report for unknown or missing files

**Access**
- FR-10 · Must · filter before vector search
- FR-11 · Must · no peer submissions
- FR-12 · Must · no unassigned Plays
- FR-13 · Must · brand isolation
- FR-49 · Should · inactive Plays not searchable
- FR-50 · Should · PostgreSQL row-level security

**Query**
- FR-14 · Must · classify the question
- FR-15 · Must · grounded answer
- FR-16 · Must · Search Boundary Guardrail, exact text, no retrieval
- FR-17 · Must · General Professional Knowledge Fallback with disclaimer
- FR-18 · Must · Proprietary Data Guardrail
- FR-19 · Must · first-person history
- FR-20 · Should · typos
- FR-21 · Should · multi-source answers
- FR-22 · Must · manipulation resistance
- FR-36 · Must · score questions from PostgreSQL
- FR-38 · Must · configurable grounding threshold
- FR-39 · Should · "You have no practice submissions yet."
- FR-40 · Should · mixed queries
- FR-43 · Should · My-Plays questions

**Answer and UI**
- FR-23 · Must · citations with file and location
- FR-24 · Must · cite only retrieved and allowed pieces
- FR-25 · Must · token streaming
- FR-26 · Should · skeleton
- FR-27 · Should · collapsible trace
- FR-28 · Must · backend sends all UI fields
- FR-29 · Must · friendly errors
- FR-37 · Must · clear the screen and stop the stream on user switch
- FR-41 · Must · number check
- FR-42 · Should · basic source links and thumbnails
- FR-44 · Should · 3 starter questions
- FR-45 · Must · landing page
- FR-46 · Should · settings page

**Delivery and quality**
- FR-30 · Must · `docker compose up`
- FR-31 · Must · environment configuration and `.env.example`
- FR-32 · Should · guardrail texts in config
- FR-33 · Must · README
- FR-34 · Must · demo link or video
- FR-35 · Must · golden suite S-01 to S-20 with the group-A scorecard
- FR-47 · Should · brief cases run literally (L-01 to L-09)

Totals: 32 Must-have, 18 Should-have.

### Non-Functional Requirements
- NFR-01 · Security · Must · zero cross-company or cross-user leaks · target: leak rate 0
- NFR-02 · Security · Must · no secrets in code or repo · target: secret scan clean
- NFR-03 · Grounding · Must · every fact traces to a cited piece · target: key-fact and citation checks pass
- NFR-04 · Reliability · Must · dependency failure gives a clear error, no crash, no partial leak
- NFR-05 · Portability · Must · runs with only Docker and an API key
- NFR-06 · Performance · Should · time to first token measured and reported · target: to validate
- NFR-07 · Observability · Should · one structured log line per query
- NFR-08 · Accessibility · Should · keyboard use, focus states, contrast
- NFR-09 · Data handling · Must · files read as UTF-8
- NFR-10 · Security · Must · rate limit and query length cap

### Assumptions
- The brief's test cases are illustrative; real data wins where they differ (PRD A-01, confirmed against data).
- Picking a user stands in for sign-in (PRD A-02, brief §2.A).
- Not-started ("assigned") Plays are searchable (PRD Q-02 default; not explicitly confirmed).
- Per-query token counts (400 in / 50 out for the classifier, 2,000 in / 300 out for an answer) are estimates.
- All content is English (to be measured by the load report's language check).

### Open Questions
- **OQ-01** · Brief Case 4.3 is cut off after its title; assumed to test obfuscated off-topic queries (S-13). Owner: Author. Needed by: README. Blocking: No. Status: Closed: covered by scenario S-13 ("t3ll me a j0ke"), which passes.
- **OQ-02** · Are not-started Plays searchable? Default yes. Owner: Author. Needed by: Phase 4. Blocking: No. Status: Closed: default kept, not-started Plays are searchable.
- **OQ-03** · After the core, RLS before the settings page? Recommended yes. Owner: Author. Needed by: Phase 10. Blocking: No. Status: Closed: RLS was built before the settings page.
- **OQ-04** · Chunking A vs B, vector vs hybrid search, threshold value. Owner: Author. Needed by: end of Phase 3. Blocking: Yes for Phase 4 onward. Status: Closed 2026-11-26 — chunking B, vector search only, 5 sources, threshold 0.35 (decision D-34).
- **OQ-05** · Unverified technical points: structured output on `gpt-6-luna`, exact openai SDK version, RLS per-request session setting, Qdrant top-level filter with `prefetch`. Owner: Author. Needed by: the phase that uses each. Blocking: No. Status: Closed: each point was proven in the phase that used it (tests in CI).

### Requirements Traceability

Grouped by delivery phase. Status of every item: Planned.

- **Phase 1** · FR-30, FR-31, NFR-02, NFR-05; stream path for FR-25 · Components: compose, API, frontend shell · Evidence: fresh `docker compose up`, fake stream visible in the browser (R-04)
- **Phase 2** · FR-05 (tables), FR-07, FR-08 (normalize), FR-09, NFR-09 · Component: loader · Evidence: unit tests on validators, load report counts, AC-21 to AC-24
- **Phase 3** · FR-05 (content), FR-06, FR-08 (2 PDFs, feedback-only), FR-20 (measured), FR-38 (calibration) · Components: chunkers, embedder, Qdrant store · Evidence: chunker unit tests, spike scorecard (R-01, R-05)
- **Phase 4** · FR-10, FR-11, FR-12, FR-13, FR-49, NFR-01 · Components: access module, retriever · Evidence: leak tests for 218 users, attack test, S-07 to S-11 at retrieval level (R-03)
- **Phase 5** · FR-14, FR-16, FR-22, FR-20 (correction) · Component: classifier · Evidence: classifier check on 15–30 labeled queries (R-02, R-09)
- **Phase 6** · FR-15, FR-17, FR-18, FR-19, FR-21, FR-23, FR-24, FR-28, FR-29 (API), FR-32, FR-36, FR-38, FR-39, FR-40, FR-41, FR-43, NFR-03, NFR-04, NFR-07, NFR-10 · Components: router, answer writer, checks, structured path, API · Evidence: unit and integration tests with a fake AI, fault-injection tests
- **Phase 7** · FR-01, FR-02, FR-03, FR-04, FR-25, FR-26, FR-27, FR-29 (UI), FR-37, FR-42, FR-44, FR-45, NFR-08 · Component: frontend · Evidence: browser end-to-end test, AC-01 to AC-03, AC-25 to AC-28, AC-32, AC-33, AC-44, AC-45
- **Phase 8** · FR-35, FR-47, NFR-06 · Component: golden suite · Evidence: scorecard for S-01 to S-20 and L-01 to L-09 (R-08)
- **Phase 9** · FR-33, FR-34 · Evidence: README checklist, video file in the repo
- **Phase 10** · FR-50, FR-46, FR-48 (remaining parts) · Evidence: AC-53, AC-46 to AC-48, AC-50, AC-51
- **Phase 11** · Observability gate (PRD R-07) · Evidence: traces visible per query
- **Bonus stage** · WH-01 to WH-08 · Deferred; described in the README

**PRD alignment:** all FR-/NFR- IDs, MoSCoW priorities, USF and AC IDs and User/Suggested sources are preserved. Deferred items (WH-01 to WH-08) stay deferred. No suggestion was promoted without the author's decision.

---

## 3. Architecture

### System Overview

```mermaid
flowchart TD
    B[Browser] --> F[Frontend - Next.js]
    B -->|SSE stream, user ID in header| A[API - FastAPI]
    A --> P[(PostgreSQL 18 - tables, settings)]
    A --> Q[(Qdrant 1.20 - text pieces)]
    A --> O[OpenAI API - external]
    L[Loader - runs once, then stops] --> P
    L --> Q
    L --> O
    D[/database, /assets, /raw_assets on disk/] --> L
    D -->|raw files, read-only| A
```

Request path for one question (router pattern, D-13):

1. Verify the user from the header (exists, active).
2. Classify the question (AI call 1).
3. Off-topic → fixed Search Boundary text from code. Stop.
4. Read the user's access scope from PostgreSQL (company, active assigned Plays, own submissions).
5. Per need: search Qdrant with the access filter (knowledge, history), or run a fixed query (scores, My Plays).
6. If the best score is under the grounding threshold: company-specific question → fixed Proprietary text; general sales question → AI answer plus the fixed disclaimer.
7. Fetch parents, remove duplicates, write the answer (AI call 2), stream tokens.
8. Run the number check and citation check; send citations, trace and `done`.
9. Write one JSON log line.

### Component Breakdown

#### Loader
- **Responsibility:** read tables and assets, normalize, reject bad rows, fill PostgreSQL, chunk, embed, fill Qdrant, verify, print the load report. Runs once and stops; skips work when the input fingerprint is unchanged (D-19, D-20).
- **Key interfaces:** reads `/database`, `/assets`, `/raw_assets`; writes PostgreSQL and Qdrant; calls OpenAI embeddings.
- **Technology:** Python 3.13, psycopg 3.3.9, qdrant-client 1.20.0, openai SDK, pypdf. Same image as the API.

#### Access module
- **Responsibility:** the only code that reads user-scoped tables. Returns the access scope for a verified user and builds the Qdrant filter.
- **Key interfaces:** `get_scope(user) -> AccessScope`; `build_filter(scope) -> Filter`.
- **Technology:** plain parameterized SQL through psycopg.

#### Retriever
- **Responsibility:** the single search function. Embeds the query, searches with the access filter inside, fetches parents (with the filter again), removes duplicates, returns pieces with scores.
- **Key interfaces:** `search(user, query, sources) -> list[RetrievedPiece]`.
- **Technology:** qdrant-client; `text-embedding-3-small` (D-06).

#### Classifier
- **Responsibility:** one AI call returning a fixed form: needs, company-specific flag, off-topic part, corrected query (D-23).
- **Technology:** `gpt-6-luna`, reasoning "none", structured output checked by Pydantic (D-12).

#### Router and paths
- **Responsibility:** plain Python that picks and runs the fixed paths: off-topic, knowledge, history, scores, My Plays, general sales, mixed (D-13, D-14).

#### Answer writer and checks
- **Responsibility:** grounded, streamed answer with piece numbers; sentinel handling; number check; citation check; mapping numbers to file and location.
- **Technology:** `gpt-6.1-terra`, reasoning "none", Responses API streaming.

#### API
- **Responsibility:** HTTP endpoints, user verification dependency, SSE stream, rate limit, query length cap, error mapping, file serving after the access check (D-15, D-16, D-22).
- **Technology:** FastAPI 0.165.0.

#### Frontend
- **Responsibility:** landing, search and settings pages; reads the SSE stream; clears state on user switch (D-17).
- **Technology:** Next.js 16.4.6, TypeScript, Tailwind CSS, one icon set. The browser calls the API stream directly.

### Data Flow and Trust Boundaries

- **Inside the trust zone:** frontend, API, loader, PostgreSQL, Qdrant, files on disk.
- **Outside:** the browser (untrusted input: header user ID, query text) and OpenAI (receives queries and the allowed text pieces).
- **Data classes:** company training content and user practice history are sensitive (per-tenant, per-user). Company and user lists are readable by design (the brief's picker).
- **Boundary rules:** the user ID is taken only from the request header, never from AI output; forbidden pieces never reach the AI because the filter runs inside the search; file paths come from the database by asset ID.

### Data Models

#### PostgreSQL (the brief's schema and column names, D-21)
```
company(id PK, name, description)
user(id PK, username UNIQUE, display_name, role, segment, created_at, is_active, company_id FK)
play(id PK, company_id FK, title, description, created_at, is_active)
play_assignment(id PK, user_id FK, play_id FK, assigned_date,
                status CHECK in ('assigned','in_progress','completed'), completed_at)
rep(id PK, prompt_text, rep_title, rep_type CHECK in ('watch','practice'),
    play_id FK, company_id FK, asset_id FK NULL, created_at)
asset(id PK, type, file_name, created_at, company_id FK, has_json bool, raw_file NULL, thumbnail NULL)
submission(id PK, user_id FK, rep_id FK, submitted_at, submission_type, asset_id FK, company_id FK)
feedback(id PK, submission_id FK, company_id FK, score CHECK 0..10, text, created_at)
app_settings(key PK, value, updated_at)
load_run(id PK, started_at, finished_at, input_fingerprint, report jsonb, status)
```
`has_json`, `raw_file` and `thumbnail` on `asset` are loader-derived additions.

#### Qdrant piece (one collection, D-05, D-21)
```
vector: 1536 floats (text-embedding-3-small), cosine
payload:
  chunk_id, parent_id, level (parent|child),
  kind (pdf_page|section|table_row|transcript|segment|image|text_submission|feedback|flashcard|document),
  source (knowledge|history),
  company_id, play_id, rep_id            # knowledge
  user_id, submission_id                 # history
  asset_id, file_name,
  page, table_id, table_title, start, end,   # citation location
  text, embedding_model
```

### Data Integrity and Lifecycle
- **Integrity:** unique username, foreign keys, status and score checks; tables are saved in one transaction; the loader rejects bad rows first and reports them.
- **Indexes and scale:** PostgreSQL indexes on `play_assignment(user_id)`, `submission(user_id)`, `feedback(submission_id)`, `rep(play_id)`. Qdrant payload indexes on every filtered field, created before loading; `company_id` with `is_tenant: true`. Corpus is about 302 pieces plus feedback (Measured), so every filtered search is an exact comparison (Verified, Qdrant docs).
- **Migrations:** one `schema.sql` applied by the loader; no migration tool in the MVP (README: add one for production).
- **Lifecycle:** deterministic piece IDs make reloading overwrite instead of duplicate; `docker compose down -v` resets everything; no backups (local demo).
- **Isolation:** payload partitioning in Qdrant with the filter inside the single search function; one data-access module for tables; row-level security as a second lock in Phase 10 (D-24).

### API Surface

- `GET /api/health` · system and dependency status · no user needed
- `GET /api/companies` · the companies · no user needed
- `GET /api/companies/{id}/users` · active users of a company · no user needed
- `GET /api/me` · name, segment, Plays, starter questions · user header
- `POST /api/search` · body `{ query }`; SSE events `token`, `citation`, `trace`, `error`, `done` · user header
- `GET /api/assets/{id}/file` · raw PDF or image after the access check · user header
- `GET /api/settings`, `PUT /api/settings`, `POST /api/settings/reset` · Phase 10 · no sign-in (PRD R-10)

Non-stream responses use `{ success, data, error }`.

### Tech Stack

- **Frontend:** Next.js 16.4.6, TypeScript, Tailwind CSS — several pages and room for sign-in later (D-17).
- **Backend:** Python 3.13, FastAPI 0.165.0, Pydantic — streaming and input checks built in (D-15, D-18).
- **Orchestration:** plain Python router; LangGraph noted as the later step (D-14).
- **AI:** OpenAI `gpt-6-luna` (classifier), `gpt-6.1-terra` (answers), `text-embedding-3-small` (D-06, D-12).
- **Databases:** PostgreSQL 18 (psycopg 3.3.9) and Qdrant v1.20.2 (qdrant-client 1.20.0) — the brief's stack (D-21, D-30).
- **Tests:** pytest, one browser end-to-end test (D-27).
- **Hosting:** local Docker Compose (D-30).

### Detected Stack Constraints
Greenfield — no existing code. Constraints from the brief: Python with Flask or FastAPI, PostgreSQL, Qdrant, Docker Compose with one command, `.env.example`. Local tools observed: Docker 29.0.1, Compose v2.40.3, Python 3.13.12, Node 22.22.0, git 2.43.0.

### Security and Privacy Architecture
- **Actors / assets / trust boundaries:** reps and reviewers in the browser; assets are tenant content, practice history, the OpenAI key; boundaries as above.
- **AuthN/AuthZ:** no real sign-in (brief). A header carries the user ID; one dependency verifies it. Authorization is by company → assigned active Plays → own submissions, enforced in the access module and the single search function.
- **Threat scenarios & controls:** see decision D-25. In short: cross-tenant and peer access (filter in code, loader rejects, leak tests); prompt injection (layers in D-23); invented facts (threshold, number check, citation check); abuse and cost (rate limit, length cap); file access (same check, paths from the database); injection into SQL (fixed parameterized queries, the AI writes none); browser (CORS to the frontend origin, answers rendered as text).
- **Sensitive data:** the key lives only in `.env`, never logged or sent to the browser; logs keep the question text and chunk IDs, not chunk text; no encryption at rest (accepted for local demo).
- **Security verification:** leak tests on every run, a secret scan and dependency scan in the build, fault-injection tests. No compliance claim is made.
- **Residual risk, accepted and listed in the README:** spoofable header identity, open settings page, data sent to OpenAI, global settings, per-user rate limits only.

### Reliability and Failure Handling
- **Critical dependencies:** OpenAI (all answers and query embeddings), PostgreSQL, Qdrant.
- **Recovery design:** timeouts (10 s classifier, 20 s to first token; starting values), up to 2 retries with a pause before any token is shown, one retry on an invalid classifier form, cancel upstream when the client disconnects; no backup provider (D-26).
- **Continuity:** the loader must finish before the API starts; missing key stops startup with a clear message; search is read-only so retries are safe. No availability target for a local demo.

### Observability and Support
- **Signals:** one JSON log line per query with request ID, user, needs, filter counts, chunk IDs and scores, models, prompt versions, tokens, cost, time to first token, total time, outcome. The same data feeds the trace panel (D-18).
- **Reliability measures:** time to first token and error counts are reported by the golden run; no alerts.
- **Ownership:** Author. A tracing tool is chosen at the Phase 11 gate.

### Architecture Decisions (ADRs)

Full records are in the private decision log; the README summarizes them. Status is Accepted unless noted.

- D-01 provider OpenAI · D-02 structure-aware chunking, A vs B (To confirm in spike) · D-03 full text always indexed · D-04 no fixed size, no overlap, size guard · D-05 chunk metadata and IDs
- D-06 `text-embedding-3-small` · D-07 vector search by default, hybrid tested (To confirm in spike), no reranker · D-08 raw files on disk · D-09 content edge cases · D-10 retrieval spike
- D-11 PRD scope notes · D-12 `gpt-6-luna` and `gpt-6.1-terra` · D-13 router · D-14 plain Python, LangGraph later · D-15 FastAPI
- D-16 SSE over POST · D-17 Next.js, three pages · D-18 Pydantic, pytest, JSON logs · D-19 separate loader · D-20 loader input handling
- D-21 database design · D-22 API design · D-23 prompt design · D-24 no RBAC, RLS as Should-have · D-25 security review
- D-26 reliability · D-27 test strategy · D-28 build order and 6-hour timebox · D-29 versions and corpus size · D-30 cost and deployment
- D-31 one folder, in sequence, no parallel agents

### AI System Design and Evaluations
- **Task and model selection:** classifier on `gpt-6-luna`, answers on `gpt-6.1-terra`, embeddings on `text-embedding-3-small`; all model names in `.env`; no fallback provider.
- **Data and safety boundaries:** only filtered, allowed pieces reach the AI; fixed guardrail texts come from code; the AI has no tools and writes no queries.
- **Evaluation plan:**
  - Retrieval spike (Phase 3): Hit@3, MRR, Hit@3 by question type, Recall@5 on multi-source questions, score gap. Rule: the more complex option must win by at least 2 questions or clearly win a type.
  - Classifier check (Phase 5): 15–30 labeled queries, separate from the prompt's examples. Pass bar proposed: no company-specific question labeled general, and at most 1 other error; below that, change examples first, then move the classifier to `gpt-6.1-terra`.
  - Golden suite (Phase 8): leak rate, routing accuracy, exact guardrail text, key fact present, citation correct, on S-01 to S-20 and L-01 to L-09.
  - Deferred to the bonus stage: faithfulness, answer relevancy, nDCG, precision@k, robustness, latency and cost dashboards.
- **Runtime controls:** rate limit, query length cap, timeouts, per-query cost in the log, prompt versions logged.

### Shared Interfaces

Create these first; the listed work depends on them.

- **`backend/app/schemas.py`** — Pydantic models `VerifiedUser`, `AccessScope`, `PiecePayload`, `RetrievedPiece`, `ClassifierResult`, `Citation`, `StreamEvent`, `ApiEnvelope` — needed by loader, retriever, classifier, answer paths, API.
- **`backend/app/config.py`** — settings from `.env`, validated at startup — needed by every backend part.
- **`backend/app/access/`** — `get_scope`, `build_filter` — needed by retriever, structured path, file endpoint.
- **`backend/app/retrieval/retriever.py`** — `search(user, query, sources)` — needed by answer paths, leak tests, spike.
- **`backend/app/pipeline/guardrails.py`** — the fixed texts, read from settings — needed by router, golden suite, settings page.
- **`frontend/lib/types.ts`** — TypeScript mirror of `StreamEvent`, `Citation`, `ApiEnvelope` — needed by every page.
- **`backend/spikes/questions.yaml`** — labeled questions with expected sources — needed by the spike, classifier check, golden suite.

---

## 4. Strategy

### Build vs. Buy
- **Vector search:** open-source Qdrant (brief's stack).
- **AI models:** buy (OpenAI API).
- **Orchestration, chunking, checks, evals:** build in plain Python; the flow is short and the chunking is custom.
- **Tracing and AI-judged evals:** decide at the Phase 11 gate (Langfuse, LangSmith, Logfire, OpenTelemetry; Ragas, DeepEval, Pydantic Evals).

### MVP Scope
In: Phases 1 to 9 (all 32 Must-haves plus the Should-haves that sit naturally in those phases). After the core: Phase 10 (RLS, settings page, remaining loader hardening, CI). Deferred to the bonus stage: WH-01 to WH-08 (rich deep-link citations and cards, follow-up recommendations, answer feedback, Verified Truth and conflict resolution, prompt refinement, eval groups B and C, web search, real sign-in).

### Iteration Approach
Spike results set chunking, search type and the threshold before the pipeline is built. Golden-suite failures drive fixes in Phase 8. After the core, the observability layer comes before any bonus work, so live queries can become new eval cases.

### Deployment Strategy
- **Hosting platform / service:** local Docker Compose only; no cloud hosting (D-30). Changed after this plan: a live demo copy also runs on Railway.
- **Environment and region:** one local environment; data leaves only to the OpenAI API.
- **CI/CD system:** GitHub Actions for tests on push (Should-have, Phase 10); no deployment pipeline.
- **Build / start commands:** `docker compose up --build` (not yet tested; first proven in Phase 1). Services: `postgres`, `qdrant`, `loader` (runs once), `api`, `frontend`.
- **Health-check endpoint:** `GET /api/health`.
- **Environment variable names:** `OPENAI_API_KEY`, `CLASSIFIER_MODEL`, `ANSWER_MODEL`, `EMBEDDING_MODEL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL`, `LOADER_DATABASE_URL`, `QDRANT_URL`, `QDRANT_COLLECTION`, `GROUNDING_THRESHOLD`, `TOP_K`, `MAX_UNIT_TOKENS`, `MAX_QUERY_CHARS`, `RATE_LIMIT_PER_MINUTE`, `CLASSIFIER_TIMEOUT_S`, `ANSWER_FIRST_TOKEN_TIMEOUT_S`, `GUARDRAIL_SEARCH_BOUNDARY`, `GUARDRAIL_PROPRIETARY`, `FALLBACK_DISCLAIMER`, `MIXED_QUERY_NOTE`, `NO_SUBMISSIONS_TEXT`, `FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`, `LOG_LEVEL`.
- **Access prerequisites:** Docker with Compose, an OpenAI API key with access to the three models, a GitHub repository for submission.
- **Release / rollback:** submission is a git repository; `docker compose down -v` resets local state.
- **Early skeleton:** Phase 1 builds the runnable skeleton locally. The `deploy-skeleton` skill is not needed, since nothing is provisioned.

### Operating Model and Environments
Single local environment owned by the author. No alerts, backups or on-call. Versions are pinned in lock files; the demo is a recorded video.

---

## 5. Project Structure

```
reps-search/
├── docker-compose.yml
├── .env.example
├── README.md
├── database/                # tables (CSV, JSON), brief's folder name
├── assets/                  # asset JSON files
├── raw_assets/              # raw PDFs and PNGs
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml       # plus lock file
│   ├── schema.sql
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── schemas.py
│   │   ├── api/             # health, companies, me, search, assets, settings, deps
│   │   ├── access/          # scope, filter
│   │   ├── retrieval/       # retriever, parents
│   │   ├── pipeline/        # classifier, router, answer, structured, checks, guardrails
│   │   ├── llm/             # openai client, prompts/ (versioned files)
│   │   └── observability/   # query log
│   ├── loader/
│   │   ├── run.py
│   │   ├── tables.py, validate.py, report.py
│   │   ├── chunkers/        # pdf, raw_pdf, transcript, image, text, feedback, flashcard
│   │   └── embed.py, store.py
│   ├── spikes/              # retrieval_spike.py, classifier_check.py, questions.yaml
│   └── tests/               # unit/, integration/, leak/, golden/
└── frontend/
    ├── Dockerfile
    ├── package.json         # plus lock file
    ├── app/                 # page.tsx (landing), search/page.tsx, settings/page.tsx
    ├── components/
    └── lib/                 # api.ts, sse.ts, types.ts
```

---

## 6. Implementation Plan

### Timeline
- **Start date:** TBD
- **Target completion:** TBD
- **Total estimated duration:** about 5.5 to 6 hours for Phases 1 to 9 (Assumed; guesses, not measured). This is above the brief's 4-hour benchmark by the author's decision (D-28). Phase 10 adds about 1.5 hours; Phase 11 and the bonus stage are not estimated.

Tests are written first for pure logic in every phase. Each phase ends with its checks green.

Development workflow (D-32): while coding, only `postgres` and `qdrant` run in Docker (`docker compose up -d postgres qdrant`); the API, loader and frontend run directly with auto reload. Every phase ends with one full `docker compose up --build` run and that phase's check, then the author's manual test and commit. The "How to Test Locally" commands below are the phase-end Docker form.

### Phase 1: Setup and stream skeleton — about 25 min

**Goal:** one command starts all services, and a fake answer streams from the API to the browser.

**Features Completed:**
- Runnable skeleton with health check — verified by a fresh start
- End-to-end SSE path with fake tokens — verified in the browser (R-04)

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-30, FR-31, NFR-02, NFR-05; stream path for FR-25
- Depends on: none
- Owner/reviewer: Author

**Deliverables:**
- [x] Repository layout; data folders renamed to `database/`, `assets/`, `raw_assets/`
- [x] `docker-compose.yml` with five services and health checks
- [x] `.env.example`, `.gitignore`, lock files
- [x] `config.py` and `schemas.py` (shared interfaces)
- [x] `GET /api/health`; fake `POST /api/search` stream; a bare search page that renders tokens

**Key Tasks:**
1. Create the folders and Dockerfiles; pin versions (D-29).
2. Write `config.py` with startup validation (missing key stops the start).
3. Write `StreamEvent` and the SSE helper; emit fake tokens.
4. Frontend: read the stream with `fetch` and render tokens; CORS to the frontend origin.

**How to Test Locally:**
```bash
cp .env.example .env   # add the API key
docker compose up --build
curl http://localhost:8000/api/health
```
- Open `http://localhost:3000` — fake words appear one by one.
- Remove the key from `.env` and restart — the API stops with a clear message.

**Success Criteria:**
- Fresh start succeeds; health returns success; tokens render incrementally.

**Definition of Done / Quality Gate:**
- Unit tests for config validation pass; no secret in the repo.

**Release / Rollback Note:**
- None.

**Risks:**
- Next.js container or stream buffering problems — mitigation: the browser calls the API directly; fall back to React + Vite if the Next.js server blocks progress (D-17 revisit rule).

---

### Phase 2: Load the tables — about 35 min

**Goal:** clean tables in PostgreSQL, bad rows rejected with reasons, load report printed.

**Features Completed:**
- Table ingestion with validation — verified by the report and tests

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-05 (tables), FR-07, FR-08 (normalize), FR-09, NFR-09
- Depends on: Phase 1
- Owner/reviewer: Author

**Deliverables:**
- [x] `schema.sql` with constraints
- [x] Table readers (UTF-8), normalizers, validators
- [x] Load report and `load_run` row; fingerprint skip

**Key Tasks:**
1. Tests first for validators: cross-company assignment, missing Play, missing user, missing Rep, status spellings.
2. Read the 7 CSV files and the wrapped company JSON; rename `prompt_title`/`prompt_type`.
3. Reject and record bad rows; save good rows in one transaction.
4. Mark each asset with `has_json`, `raw_file`, `thumbnail`.

**How to Test Locally:**
```bash
docker compose run --rm loader python -m loader.run --tables-only
docker compose logs loader
```
- The report shows 5 companies, 224 users, 15 Plays, 37 Reps, 63 assets, and the rejected rows with reasons (11 cross-company assignments, assignments to missing Plays, `sub-hex-005`, `sub-hex-019` to `021`).

**Success Criteria:**
- AC-21 to AC-24 for the table part; fred-sentivue has no Hexaloom assignment after load.

**Definition of Done / Quality Gate:**
- Validator unit tests and one integration test against PostgreSQL pass.

**Release / Rollback Note:**
- Reload is safe: the tables are replaced in one transaction.

**Risks:**
- A defect type not yet seen — mitigation: integrity checks run on every load (D-20).

---

### Phase 3: Pieces, embeddings and the retrieval spike — about 50 min

**Goal:** all content in Qdrant with labels, and measured answers for chunking, search type and threshold.

**Features Completed:**
- Content ingestion for PDF, video, audio, image, text, feedback and the 2 raw PDFs
- Retrieval spike scorecard (R-01) and Zaloric table check (R-05)

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-05 (content), FR-06, FR-08, FR-20, FR-38
- Depends on: Phase 2
- Owner/reviewer: Author

**Deliverables:**
- [x] Chunkers per format with parents and children, size guard, deterministic IDs
- [x] Embedding in batches with retries; Qdrant collection with payload indexes created first
- [x] `spikes/questions.yaml` (about 20 questions plus 3–4 multi-source, expected sources written before any run)
- [x] Spike scorecard and the decisions recorded in the decision log (D-02, D-07, threshold)

**Key Tasks:**
1. Tests first for each chunker using real files (for example `ballistic_absorption_data` page 1 gives 1 page, 4 rows, 3 sections).
2. Raw PDF path: extract with pypdf, clean whitespace, whole-document parent for short files.
3. Load once as option B with `kind` and `level` labels.
4. Run 1: A vs B with vector search. Run 2: the winner with hybrid search, skipped if run 1 is near-perfect.
5. Record the score gap and set `GROUNDING_THRESHOLD`.

**How to Test Locally:**
```bash
docker compose run --rm loader python -m loader.run
docker compose run --rm api python -m spikes.retrieval_spike
```
- The load report shows piece counts by kind (about 67 parents and 235 children from JSON, plus PDFs and feedback).
- The spike prints Hit@3, MRR, Hit@3 by type, Recall@5 and the score gap for each option.

**Success Criteria:**
- Expected source in the top 3 for S-01, S-02, S-04, S-05 and S-15 with the chosen setup.
- Zaloric page 2 rows are read together with the Table 3 headers.
- A threshold value that separates answerable from unanswerable spike questions, or a recorded finding that it does not.

**Definition of Done / Quality Gate:**
- Chunker unit tests pass; decisions D-02 and D-07 updated to Decided.

**Release / Rollback Note:**
- Deterministic IDs make reloading overwrite.

**Risks:**
- Scores do not separate answerable from unanswerable questions — mitigation: keep the answer writer's sentinel as the second check and record the limit.
- Typo questions fail — mitigation: corrected query from the classifier (Phase 5), searched alongside the original.

---

### Phase 4: Access filter and leak tests — about 30 min

**Goal:** a single search function that cannot return forbidden pieces, proven by tests.

**Features Completed:**
- Access scope and filtered retrieval with parent fetch
- Leak test suite (R-03)

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-10, FR-11, FR-12, FR-13, FR-49, NFR-01
- Depends on: Phase 3 (and OQ-04 settled)
- Owner/reviewer: Author

**Deliverables:**
- [x] `access/` module: scope from PostgreSQL (company, active assigned Plays, own submissions)
- [x] `retriever.search` with the filter built inside; parent fetch with the filter again; de-duplication
- [x] Leak tests for all 218 active users and the attack test

**Key Tasks:**
1. Tests first for `build_filter` (no Plays, one Play, inactive Play, no submissions).
2. Implement scope queries through the one data-access module.
3. Leak test: for each active user, every result is in scope.
4. Attack test: query with another company's own vector; nothing outside the scope returns.

**How to Test Locally:**
```bash
uv run --directory backend pytest tests/leak tests/unit/test_access_filter.py tests/unit/test_single_search_path.py
```
- All leak tests pass; sophie-aetheris gets no Kyberon piece; daphne-kyberon gets no piece from harvey-kyberon's submission.

**Success Criteria:**
- Leak rate 0 across 218 users; S-07 to S-11 return nothing at retrieval level.

**Definition of Done / Quality Gate:**
- No code path searches Qdrant outside `retriever.search` (checked by a test that scans imports).

**Release / Rollback Note:**
- None.

**Risks:**
- A second search path added later without the filter — mitigation: the import-scan test.

---

### Phase 5: Classifier and classifier check — about 25 min

**Goal:** a classifier that labels questions reliably enough to route on.

**Features Completed:**
- Classifier with a fixed, validated form
- Classifier check results (R-02, R-09)

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-14, FR-16, FR-22, FR-20
- Depends on: Phase 1 (independent of Phases 2 to 4)
- Owner/reviewer: Author

**Deliverables:**
- [x] `prompts/classifier_v1` with 8–12 examples; `ClassifierResult` model
- [x] 15–30 labeled check questions, different from the prompt's examples
- [x] Check script and recorded result

**Key Tasks:**
0. (Added 2026-11-26, D-35) The classifier form also returns the names in the question with spelling fixed, and marks a question about another person's submission; add examples for both to the prompt and to the labeled check set.
1. One test call to confirm structured output on `gpt-6-luna` (OQ-05).
2. Write the prompt: role, examples, delimiters, "unclear means professional".
3. Run the check; fix examples; if still under the bar, switch `CLASSIFIER_MODEL` to `gpt-6.1-terra`.

**How to Test Locally:**
```bash
uv run --directory backend python -m spikes.classifier_check
```
- Prints per-question labels, errors, and the count by error type.

**Success Criteria:**
- No company-specific question labeled as general; at most 1 other error; "t3ll me a j0ke" labeled off-topic.

**Definition of Done / Quality Gate:**
- Unit tests for form validation and the retry-on-invalid-form path pass with a fake AI.

**Release / Rollback Note:**
- Model name is a `.env` value.

**Risks:**
- General vs company-specific stays fuzzy — mitigation: for general questions the Plays are searched first, and the grounding threshold decides.

---

### Phase 6: Answer paths and API — about 50 min

**Goal:** every question type returns the right, checked result through the real API.

**Features Completed:**
- Router with all paths; grounded streamed answers with citations
- Fixed guardrail texts, fallback with disclaimer, mixed queries, score and My-Plays answers
- Number check, citation check, query log, rate limit, error handling

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-15, FR-17, FR-18, FR-19, FR-21, FR-23, FR-24, FR-28, FR-29, FR-32, FR-36, FR-38, FR-39, FR-40, FR-41, FR-43, NFR-03, NFR-04, NFR-07, NFR-10
- Depends on: Phases 4 and 5
- Owner/reviewer: Author

**Deliverables:**
- [x] `router.py`, `answer.py`, `structured.py`, `checks.py`, `guardrails.py`
- [x] `prompts/answer_v1`; sentinel handling with a short token hold-back
- [x] Real `POST /api/search`; `GET /api/companies`, `/users`, `/me`, `/assets/{id}/file`
- [x] JSON query log; rate limit; query length cap; timeouts and retries

**Key Tasks:**
0. (Added 2026-11-26, D-34 and D-35) Retrieval uses chunking B with parent fetch, 5 sources and `GROUNDING_THRESHOLD` 0.35. Build the three "no answer" checks in order: score limit → name check (tolerant spelling, switched on only if it refuses no answerable question) → the answer writer's sentinel. Refuse questions about another person's submission without a search.
1. Tests first for the number check (normalization: "32 percent" = "32%", "15x") and citation mapping.
2. Fixed parameterized queries for scores and Plays.
3. Wire the paths; multi-need questions run both searches and merge.
4. Run the number check in log-only mode first; enable blocking after Phase 8 tuning (R-08).
5. Fault-injection tests: OpenAI error, invalid classifier form, Qdrant down.

**How to Test Locally:**
```bash
docker compose up -d
curl -N -X POST http://localhost:8010/api/search \
  -H "X-User-Id: a1b2-401" -H "Content-Type: application/json" \
  -d '{"query":"What is the eradication rate for Streptococcus pneumoniae?"}'
```
- The stream shows tokens, a citation for `amproxin_guide.pdf` Page 1 Table 1, a trace and `done`.
- The same call with "Tell me a joke" returns the exact Search Boundary text and no retrieval.

**Success Criteria:**
- S-01, S-06, S-12, S-17 and S-19 behave as specified through the API.

**Definition of Done / Quality Gate:**
- Unit and integration tests (fake AI) pass; backend logic coverage at or above 80%.

**Release / Rollback Note:**
- Number-check blocking is a config flag.

**Risks:**
- Number check blocks correct answers — mitigation: log-only first, tune in Phase 8.
- Sentinel leaks into the stream — mitigation: hold back the first tokens; test.

---

### Phase 7: Landing and search pages — about 60 min

**Goal:** the reviewer can pick a user and search from the browser with all required UI behavior.

**Features Completed:**
- Landing page with company and user selection
- Search page: streaming answer, skeleton, citations with links or thumbnails, collapsible trace, starter questions, errors
- Clear and stop on user switch

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-01, FR-02, FR-03, FR-04, FR-25, FR-26, FR-27, FR-29, FR-37, FR-42, FR-44, FR-45, NFR-08
- Depends on: Phase 6
- Owner/reviewer: Author

**Deliverables:**
- [x] `app/page.tsx`, `app/search/page.tsx`, shared components, `lib/sse.ts`, `lib/types.ts`
- [x] Theme tokens for light and dark, focus states, one icon set
- [x] One browser end-to-end test (first checked by hand on 2026-11-27; now automated with Playwright and run in CI)

**Key Tasks:**
1. Landing: selectors, disabled start button until a user is chosen.
2. Search: abortable stream reader; render events by type; answers as text, not HTML.
3. User switch: abort the request and reset all state.
4. Raw file open: fetch with the header, then open the blob.

**How to Test Locally:**
```bash
docker compose up
```
- Open `http://localhost:3000`, choose Kyberon and daphne-kyberon, start searching.
- Ask "When did I mention cooling energy costs?" — tokens stream, the citation shows the audio timestamp.
- Switch to sophie-aetheris mid-answer — the stream stops and the screen clears.

**Success Criteria:**
- AC-01 to AC-03, AC-25 to AC-28, AC-32, AC-33, AC-44, AC-45.

**Definition of Done / Quality Gate:**
- End-to-end test passes; typecheck and lint clean; keyboard navigation works.

**Release / Rollback Note:**
- None.

**Risks:**
- UI work overruns — mitigation: trace panel and thumbnails are Should-haves and go last.

---

### Phase 8: Golden suite and fixes — about 30 min

**Goal:** a scorecard that shows the system meets its targets, and fixes for what fails.

**Features Completed:**
- Automated golden run for S-01 to S-20 and L-01 to L-09 with the group-A scorecard

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-35, FR-47, NFR-06
- Depends on: Phase 6 (API); Phase 7 not required
- Owner/reviewer: Author

**Deliverables:**
- [x] `backend/evals/` runner (was planned as `tests/golden/`) and scorecard (leak rate, routing accuracy, exact guardrail text, key fact present, citation correct, time to first token)
- [x] Tuned number-check normalization; blocking enabled
- [x] Confirmed result for L-05 (refused: only coach feedback exists, no transcript)

**Key Tasks:**
0. (Added 2026-11-26, D-35) Grow the retrieval question set towards about 60 answerable and 20 not-answerable questions covering every company; report refusal accuracy (not-answerable refused, answerable refused by mistake); re-check the 0.35 threshold; run the retrieval test as a regression check.
1. Encode expected results per scenario.
2. Run, read failures, fix prompts or thresholds, re-run.
3. Record the final scorecard in the README.

**How to Test Locally:**
```bash
uv run --directory backend python -m evals.run_golden
```
- Prints one line per scenario and the totals.

**Success Criteria:**
- 20 of 20 golden scenarios; leak rate 0; exact guardrail text 100%; every brief case result documented.

**Definition of Done / Quality Gate:**
- Any remaining failure is listed in the README with its reason.

**Release / Rollback Note:**
- None.

**Risks:**
- AI answers vary between runs — mitigation: checks look for key facts and exact fixed texts, not whole answers.

---

### Phase 9: README and demo video — about 30 min

**Goal:** a submission a reviewer can run and understand quickly.

**Features Completed:**
- README and walkthrough video

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-33, FR-34
- Depends on: Phase 8
- Owner/reviewer: Author

**Deliverables:**
- [x] README: run steps, component reasoning and rejected alternatives (from the decision log), production changes, brief-case list with reasons, scorecard, 1–2 AI-usage notes, bonus approaches, real time spent
- [x] Walkthrough video (Loom links in the README)

**Key Tasks:**
1. Write the README from the decision log.
2. Record the demo: one answer, one refusal of each tier, a user switch, the trace.

**How to Test Locally:**
```bash
git clone <repo> fresh && cd fresh && cp .env.example .env && docker compose up --build
```
- Follow only the README on a fresh clone; the app works.

**Success Criteria:**
- Fresh-clone run succeeds using the README alone.

**Definition of Done / Quality Gate:**
- Secret scan clean; no real key in the repo or the video.

**Release / Rollback Note:**
- None.

**Risks:**
- The video shows the API key — mitigation: record with the `.env` file closed.

---

### Phase 10: Should-haves after the core — about 1.5 hours

**Goal:** a second lock on the tables, live guardrail changes, and a loader that survives new file shapes.

**Features Completed:**
- PostgreSQL row-level security
- Settings page
- Remaining loader hardening and CI

**Requirements / Dependencies / Owners:**
- PRD IDs: FR-50, FR-46, FR-48 (flashcards, both shapes, skip-and-report)
- Depends on: Phase 8 green
- Owner/reviewer: Author

**Deliverables:**
- [x] RLS policies, two database accounts, per-request user setting, test AC-53
- [x] `app_settings` endpoints with validation and logging; `app/settings/page.tsx`
- [x] Flashcard chunker, tolerant readers, tests AC-50 and AC-51
- [x] GitHub Actions workflow for unit, integration and leak tests

**Key Tasks:**
1. RLS first (OQ-03): verify the session-setting approach with the driver, then policies with `FORCE ROW LEVEL SECURITY`.
2. Settings: environment values as defaults, saved values override, reset action.
3. Loader shapes and flashcards.
4. CI workflow without any OpenAI key.

**How to Test Locally:**
```bash
uv run --directory backend pytest tests/integration/test_rls.py tests/integration/test_live_settings.py
```
- With the session set to daphne-kyberon, selecting all feedback returns only hers.
- Change the Search Boundary text in Settings, ask an off-topic question, see the new text.

**Success Criteria:**
- AC-46 to AC-48, AC-50, AC-51, AC-53; the golden suite still passes.

**Definition of Done / Quality Gate:**
- Leak tests and golden suite re-run green after RLS.

**Release / Rollback Note:**
- RLS can be switched off per table if it breaks the demo.

**Risks:**
- RLS with pooled connections leaks the user setting between requests — mitigation: set it per transaction and test two users in sequence.

---

### Phase 11: Observability gate — not estimated

**Goal:** see what each live query did before any bonus work starts.

**Features Completed:**
- Per-query tracing in a tool chosen at this gate

**Requirements / Dependencies / Owners:**
- PRD IDs: PRD R-07, NFR-07
- Depends on: Phase 9
- Owner/reviewer: Author

**Deliverables:**
- [x] Fresh check of Langfuse, LangSmith, Logfire and OpenTelemetry (hosting, data location, effort): LangSmith chosen
- [x] Chosen tool wired to the answer pipeline (tracing and evaluations)

**Key Tasks:**
1. Verify current versions and hosting needs.
2. Decide and record in the decision log.
3. Emit traces from the existing log points.

**How to Test Locally:**
```bash
docker compose up
```
- Run three queries and see three traces with tier, filter, sources, latency and cost.

**Success Criteria:**
- Every query appears as one trace; no chunk text or key in the traces.

**Risks:**
- A self-hosted tool needs several extra containers — mitigation: keep it in a separate compose profile.

---

### Bonus stage (after the gate) — not planned in detail

WH-01 to WH-08 in the order the live review suggests, starting with eval groups B and C. Each item gets its own plan when it starts. The README describes the approach for each, as the brief asks.

---

## 7. Cost Analysis

**Planning estimate from 2026-11-26.** It assumed no prompt caching and longer prompts. It is superseded by the measured cost in README section 6: $0.0007 per question measured, $0.0015 per question for planning.

### Development Costs
- **Phases 1 to 9:** about 5.5 to 6 hours of one person (Assumed). No paid tools.
- **Phase 10:** about 1.5 hours (Assumed).
- **OpenAI use during the build** (spike, checks, golden runs): under $0.50 (Assumed).

*Assumptions: one developer; no hourly rate applied (take-home).*

### Estimate Confidence and Sources
- **Embedding price** · $0.02 per 1M tokens · OpenAI pricing page, 2026-11-26 · High
- **Model prices** · `gpt-6-luna` $0.10 / $0.50, `gpt-6.1-terra` $1.00 / $5.00 per 1M input / output · OpenAI pricing page, 2026-11-26 · High
- **Corpus size** · about 14,000 tokens · Measured word count × 1.4 · Medium
- **Tokens per query** · 400 / 50 classifier, 2,000 / 300 answer · Assumed · Low
- **Build hours** · Assumed · Low

### Operational Costs at Scale
Local demo: $0 infrastructure. The only running cost is OpenAI use.

- **One load of the corpus:** about $0.0003
- **One answered question:** about $0.0036
- **1,000 questions:** about $3.60
- **100,000 questions:** about $360
- **A refused question** (classifier only): about $0.00007

Production hosting was not priced, because no hosting is planned.

*Assumptions: token counts above; no prompt caching; prices as verified on 2026-11-26.*

### Alternative Cost Comparison

#### Answer model (per 1,000 answers, same token assumptions)
- **`gpt-6.1-terra` (chosen):** about $3.50
- **`gpt-6.2-sol`:** about $7.00
- **`gpt-6.2-astra`:** about $28.00

#### Embedding model (one corpus load)
- **`text-embedding-3-small` (chosen):** about $0.0003
- **`text-embedding-3-large`:** about $0.002

### Cost Summary
- **Total development:** 7 to 7.5 hours including Phase 10 (Assumed)
- **Running cost:** about $3.60 per 1,000 questions

---

## 8. Risks & Mitigations

PRD risks R-01 to R-11 keep their IDs.

- **R-01** · Retrieval quality unproven · Impact High · Likelihood Med · Validation: Phase 3 spike · Status: Closed: right source in the top 3 for 23 of 24 questions
- **R-02 / R-09** · Classifier mislabels, especially general vs company-specific · Impact High · Likelihood Med · Validation: Phase 5 check · Status: Closed: classifier check 30 of 30; the 29 scenarios include score, My-Plays and mixed questions
- **R-03** · Leak through a filtering bug · Impact Critical · Likelihood Low · Validation: Phase 4 leak tests on every run · Status: Closed: 0 leaks for all 218 active users, run in CI
- **R-04** · Streaming breaks late · Impact High · Likelihood Low · Validation: Phase 1 skeleton · Status: Closed: streaming built in Phase 1 and covered by the browser test
- **R-05** · Zaloric Table 3 split across pages · Impact Med · Likelihood confirmed (Measured) · Mitigation: whole-document parent, checked in Phase 3 · Status: Closed: scenario S-05 passes
- **R-06 / R-11** · Time overrun; the core is planned at about 6 hours against the brief's 4 · Impact Med · Likelihood High · Mitigation: Should-haves go last in each phase; the README states the real time · Status: Occurred and accepted: build timeline in README section 8
- **R-07** · Bonus features need visibility · Mitigation: Phase 11 gate · Status: Closed in a changed order: LangSmith tracing was added after the extra features
- **R-08** · Number check blocks correct answers · Impact Med · Likelihood Med · Mitigation: log-only first, tune in Phase 8 · Status: Closed: the number check passes all 29 scenarios, key facts in 14 of 14 answers
- **R-10** · Settings page without sign-in · Impact Low for a demo · Mitigation: validation, logging, reset, README note · Status: Accepted
- **R-12** · Unverified technical points (OQ-05) · Impact Med · Likelihood Low · Mitigation: one check in the phase that uses each · Status: Closed (see OQ-05)
- **R-13** · A reviewer runs the brief's cases literally and sees different results (L-05, L-06) · Impact Med · Likelihood Med · Mitigation: FR-47 and the README list · Status: Closed: the brief's cases L-01 to L-09 pass as written
- **R-14** · Scores do not separate answerable from unanswerable questions · Impact Med · Likelihood unknown · Mitigation: sentinel as second check; record the finding in Phase 3 · Status: Closed: confirmed in Phase 3; a name check and the writer's "not in my sources" check were added behind the score limit
- **R-15** · PostgreSQL 18 image details and the openai SDK version are not verified verbatim · Impact Low · Mitigation: pin what Phase 1 proves to work · Status: Closed: versions pinned in lock files

### Residual Risk and Escalation
Accepted by the author for the take-home: spoofable header identity, open settings page, data sent to OpenAI, no encryption at rest, logical (not physical) tenant separation in Qdrant, plan above the 4-hour benchmark. Decision owner: Author. No external approval exists.

---

## 9. Next Steps

Status on 2026-11-29: Phases 1 to 10 are built, Phase 11 (LangSmith) and the bonus stage are done in a changed order, and the app also runs on Railway. The README describes the final build.

1. Run `implement` on this plan, starting with Phase 1. (Done.)
2. At the end of Phase 3, record the spike results and close OQ-04. (Done: OQ-04 closed on 2026-11-26.)
3. After Phase 9, **add the observability layer (Phase 11) before any bonus work**. (Done after the bonus features instead.)

### Architecture Review and Sign-off
- **Product / Requirements** · Author · Reviewed step by step · 2026-11-26 · Open items now closed
- **Engineering** · Author · Reviewed step by step · 2026-11-26 · Open items now closed
- **Security / Privacy** · Author (self-review, D-25) · Reviewed · 2026-11-26 · No independent review
- **Operations / Delivery** · Not applicable (local demo)

### Test Strategy and Release Readiness
- **Unit** · chunkers, validators, filter builder, number check, citation mapping, settings · pytest, tests first · Exit: all pass, backend logic at or above 80% coverage · Phases 2 to 6
- **Integration** · loader results, every API endpoint, fault injection · pytest with real PostgreSQL and Qdrant, fake AI · Exit: all pass · Phases 2 to 6, 10
- **Leak** · 218 users and the attack test · pytest, no AI · Exit: leak rate 0 · Phase 4, re-run after every later phase
- **Golden** · S-01 to S-20, L-01 to L-09 · real OpenAI, on demand · Exit: all scenarios pass, exact texts 100% (now 29 of 29) · Phase 8
- **E2E** · pick user, streamed cited answer, switch clears · one browser test · Exit: passes · Phase 7
- **Security** · secret scan, dependency scan, CORS and length-cap tests · Exit: clean · Phases 1, 6, 9

### Change Log and Handoff
- **2026-11-26** · PRD 0.3 · First plan · Covers FR-01 to FR-50, NFR-01 to NFR-10, D-01 to D-30 · Review needed: No
- **2026-11-29** · Status update · Risks and open questions closed with their test evidence; cost estimate marked as superseded by the measured cost; finished deliverables ticked · Review needed: No

**Handoff to `deploy-skeleton`:** not needed. Deployment is local Docker Compose; Phase 1 creates the skeleton. Health endpoint `/api/health`; environment variable names are listed under Deployment Strategy; prerequisite is an OpenAI API key.

**Handoff to `implement`:** Phases 1 to 9 are the approved core, built in order in one working folder, with no parallel agents or extra worktrees (D-31). Each phase uses its own short branch, merged into `main` after its checks pass. Shared interfaces are listed in §3 and are created in Phase 1. Blocking decision: OQ-04, settled inside Phase 3. Test commands are given per phase.

