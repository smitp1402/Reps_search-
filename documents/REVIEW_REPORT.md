# Review Report

> Reviewed on 2026-11-29 against PROJECT_PLAN.md (plan dated 2026-11-26, PRD v0.3)

Short blocks instead of wide tables (author's format rule).

## Review Scope & Evidence

- **Mode / risk:** Full review of the whole build. Risk **high**: multi-tenant data (5 companies, 218 users), per-user practice history, an AI that sees retrieved content, and no real sign-in (header identity, accepted by design).
- **Branch / SHA:** `main` at `b1ac976`, pushed; working tree clean before this report. No PR (direct-to-main workflow).
- **Inputs:** PROJECT_PLAN.md, TEST_REPORT.md, README.md, the author's private build log, decision log and manual demo checklist, source and tests under `backend/` and `frontend/`, `docker-compose.yml`, `.github/workflows/ci.yml`.
- **How:** three read-only reviewers in parallel (security, backend correctness, frontend), then the main findings re-checked by hand in the code (marked "confirmed" below). One reviewer claim was checked and found wrong (see SEC-004).
- **Checks run now:** see Quality Gate Evidence.
- **Constraints / unknowns:** no dependency audit (`npm audit`, `pip-audit`) was run; the loader and `schema.sql` were only partly read; no runtime load test; no browser accessibility tool run. Static review cannot prove runtime behaviour.

## Summary

- **Requirements:** Must-haves are implemented and backed by tests or recorded manual checks (29/29 scenarios, 12/12 attacks, leak test 75,210 checks with 0 leaks, retrieval Hit@3 23/24). Not traced line by line for every FR in this review; earlier evidence in TEST_REPORT.md and the manual demo checklist was used. FR-34 (demo video) is **missing**. NFR-06 (latency) is measured only on a small sample.
- **Architecture:** matches the plan (router, access filter inside the single search, RLS as a second lock). Approved additions since the plan: recommendations (D-47), MCP server (D-48), feedback, voice input, LangSmith.
- **Code quality:** 0 Critical, 0 High. 9 Medium, the rest Low/Info.
- **Security / AI:** no tenant or peer leak path found. The second lock (RLS) is weaker than it looks in Docker (SEC-002, SEC-003).
- **Overall verdict:** **Ready for testing with conditions.**
- **Blocking findings:** none block testing or the demo. SEC-002 and SEC-003 should be fixed or named in the README before calling RLS a second lock.

## Requirements Status

### Functional Requirements

- **FR-01 to FR-04 (context):** Pass · Verified by the manual demo checks (A.1) and frontend tests.
- **FR-05 to FR-09, FR-48 (ingestion):** Pass · loader tests; load report rejected 18 of 94 assignments (6 cross-company).
- **FR-10 to FR-13, FR-49 (access):** Pass · Verified · `access/scope.py`, `pipeline/retriever.py` (filter applied again on parent fetch); leak test 0 leaks.
- **FR-50 (RLS):** Partial · policies exist (`db/rls.py`), but the API falls back to the owner account when the app role is unset, and the API container holds the owner password (SEC-002, SEC-003).
- **FR-14 to FR-22, FR-36, FR-38 to FR-43 (query paths):** Pass · 29/29 scenarios, classifier 30/30, refusal sets 23/23 and 24/24. Edge gap in mixed questions with no scores (CODE-005).
- **FR-23 to FR-29, FR-37, FR-41, FR-42, FR-44 to FR-46 (answer and UI):** Pass · Needs Runtime Testing for the stop/abort case (FE-003).
- **FR-30 to FR-33, FR-35, FR-47 (delivery):** Pass · CI green at `b1ac976`; README rewritten.
- **FR-34 (demo video):** Missing · README still says "link to be added".

### Non-Functional Requirements

- **NFR-01 leaks = 0:** Pass · leak tests in CI and 75,210 checks.
- **NFR-02 no secrets in repo:** Pass · `.env` ignored, CI uses a throwaway password. No secret scanner run in this review.
- **NFR-03 grounding:** Pass · number and citation checks in code; scenarios check key facts.
- **NFR-04 clear errors, no crash:** Pass with gaps · disconnects are logged as errors (CODE-004); a stopped answer looks finished (FE-003).
- **NFR-05 Docker + key only:** Pass.
- **NFR-06 latency measured:** Needs Testing · p95 5.8 s on 7 questions only.
- **NFR-07 one log line per query:** Pass · `pipeline/query_log.py`.
- **NFR-08 accessibility:** Needs Testing · several focus and announcement gaps (FE-006).
- **NFR-09 UTF-8:** Pass.
- **NFR-10 rate limit and length cap:** Pass with gaps · upload size and limiter order (SEC-001, SEC-005).

## Architecture Review

- **Tech stack:** as planned; versions pinned in `pyproject.toml` and `package.json`.
- **Components:** clean split (access, retriever, classifier, answer, checks, structured, recommend). `pipeline/orchestrator.py` (589 lines) is the weakest file for maintainability (CODE-010).
- **Data models:** as planned, plus `answer_feedback` with own-row RLS. No `FORCE ROW LEVEL SECURITY`, so the table owner is never limited.
- **API surface:** as planned, plus `/api/feedback` and `/api/transcribe`. Envelope `{ success, data, error }` kept.
- **Shared interfaces:** `core/schemas.py` and `frontend/lib/types.ts` match (checked by two reviewers).
- **Security / trust boundaries:** user from the header, scope rebuilt from the database per request; MCP user from server setting only, re-read per call.
- **Reliability / observability:** timeouts in place; the answer stream is not closed on disconnect (CODE-001); one DB connection held for the whole answer (CODE-002).

## Deviation Assessment

- **Recommendations, MCP, feedback, voice, LangSmith, live steps, citation click:** added after the plan, each recorded (decisions D-47, D-48 and the build log) and approved by the author · Accepted.
- **Test counts in the plan (20 scenarios) vs now (29 + 12 attacks):** Accepted, scope grew.
- **"Retries up to 2 before any token" (plan) vs code:** the SDK retries twice and the classifier retries twice more, so up to 6 classifier calls (CODE-011) · Needs decision.

## Code Quality Issues

### Critical (must fix before testing)
- None found.

### Warnings (should fix)
- [ ] **SEC-002** API container gets the owner DB password · `docker-compose.yml` (api uses `*backend-environment`, which includes `POSTGRES_PASSWORD`) · confirmed.
- [ ] **SEC-003** RLS silently off when `APP_DB_USER`/`APP_DB_PASSWORD` are empty · `backend/app/db/connection.py:34` (`connect_app` falls back to `connect`) · confirmed.
- [ ] **SEC-001** Upload size checked only after the body is parsed; rate limit runs after the read · `backend/app/api/routes.py:188-195` · confirmed.
- [ ] **CODE-001** Answer stream from OpenAI not closed on client disconnect · `backend/app/llm/clients.py:84-86` · confirmed.
- [ ] **CODE-002** One DB connection held during the whole LLM stream; no pool · `pipeline/orchestrator.py:492-525`.
- [ ] **CODE-003** Connection leaks if `set_current_user` or `commit` raises · `db/connection.py:36-42`.
- [ ] **CODE-004** A client disconnect is logged as outcome "error" · `pipeline/orchestrator.py:574-589`.
- [ ] **CODE-005** Mixed question with no scores: the score part is dropped silently · `pipeline/orchestrator.py:184, 519-536`.
- [ ] **FE-003** A stopped answer shows Listen, Copy and feedback as if it was finished and checked · `lib/answerState.ts:78-80`, `components/AnswerPanel.tsx:352` · confirmed.
- [ ] **FE-001** Microphone stream can leak on double click or leaving during the permission prompt · `lib/useVoiceInput.ts` (`start`).
- [ ] **FE-004** Blob URLs for opened files never revoked · `components/OpenFileButton.tsx`.

### Suggestions (optional improvements)
- [ ] **SEC-004** Tag removal is case-sensitive (`</QUESTION>` passes) · `llm/prompts/answer_v1.py:87-91`, `classifier_v1.py:108`. The reviewer's nested-tag bypass (`</quest</question>ion>`) does **not** work, because the tag is replaced by a space. Low.
- [ ] **SEC-005** No rate limit on `/health`, `/companies`, `/companies/{id}/users`; in-memory limiter per process.
- [ ] **SEC-006** Audio type is trusted from the header; check magic bytes.
- [ ] **SEC-007** LangSmith traces carry unmasked questions; apply `mask_pii`.
- [ ] **SEC-009** No `nosniff` or CSP sandbox header on the inline file route.
- [ ] **SEC-011** CI actions pinned by tag, not SHA.
- [ ] **CODE-006** `_retrieve` overwrites the best hit when `top_sources=1` with both kinds.
- [ ] **CODE-007** One citation per score row, no cap.
- [ ] **CODE-009** Recommendations may use sources from a part that was refused.
- [ ] **CODE-010** Split `orchestrator.py`; replace the `StreamEvent | bool` sentinel with a result object.
- [ ] **CODE-011** Classifier retries stack with SDK retries (up to 6 calls).
- [ ] **FE-002, FE-005, FE-006, FE-007** voice cleanup edge cases, SSE parser edge cases, accessibility focus and announcements, storage access without try/catch.

## Security and AI-Assisted Code Review

- **SEC-002** · Medium · `docker-compose.yml` · code execution in the API could connect as the table owner and skip RLS · give the API its own environment without the owner password · Open · Author · not blocking.
- **SEC-003** · Medium · `db/connection.py:34` · a deployment without the app role has no database lock and no startup error · fail or warn loudly at startup · Open · Author · not blocking.
- **SEC-001** · Medium · `routes.py:188` · a huge upload fills memory or disk before the 5 MB check · cap `Content-Length` before parsing; rate limit before reading · Open · Author · not blocking.
- **SEC-004 to SEC-011** · Low/Info · see Suggestions · Open.
- **Checked and safe:** Qdrant filter branches always name the company plus Play or user; filter applied again on parent fetch; all SQL parameterized; asset endpoint checks access, resolves the path inside the folder and gives the same 404 for "not allowed" and "missing"; feedback rows come from the scope and the DB policy; MCP tools take no user; generic 500 replies; single-origin CORS; non-root containers; ports bound to `127.0.0.1`; only a constant script uses `dangerouslySetInnerHTML`.
- **AI-specific:** guardrail texts come from code; the model never sees forbidden pieces; outputs pass number, citation and name checks; prompts are versioned and logged. No model fallback (accepted for the demo).

## Quality Gate Evidence

- **Backend lint (`ruff check`, `ruff format --check`):** Passed, exit 0; 149 files formatted (2026-11-29).
- **Backend tests (`uv run pytest`):** Passed, exit 0, all 646 collected tests (unit, integration, leak tests) against the local PostgreSQL and Qdrant.
- **Frontend types (`tsc --noEmit`):** Passed, exit 0 (2026-11-29).
- **Frontend lint (`npm run lint`):** Passed, exit 0.
- **Frontend tests (`vitest run`):** Passed, 97 of 97, 14 files.
- **CI on GitHub:** Passed, run for `b1ac976` ("chore: list FRONTEND_PORT in .env.example"), 1 m 48 s.
- **Real-model evaluations:** observed earlier, not run now: 29/29 scenarios, 12/12 attacks (TEST_REPORT.md).
- **Dependency and secret scan:** Not run.
- **Coverage figure:** Not checked in this review.

## Success Criteria

- **Phases 1 to 8:** Verified (tests, CI, recorded scenario runs).
- **Phase 9 README and demo video:** README done; video Not Met.
- **Phase 10 RLS, settings, loader shapes:** Verified with the SEC-002/003 caveat.
- **Phase 11 observability:** Verified (LangSmith tracing and evaluations).

## Test/QA Handoff

- **Runtime checks needed:** press Stop mid-answer (FE-003); disconnect mid-stream and read the query log outcome (CODE-004); mixed question for a user with no scores (CODE-005); start the API with empty `APP_DB_USER` and read `/api/health` (SEC-003); upload over 5 MB (SEC-001); keyboard-only pass over feedback, citations and the mic (FE-006).
- **Known blockers:** none.
- **Fixtures and environment:** Docker stack with loaded data; a key only for real-model runs; no secret values in reports.
- **Unsafe until fixed:** none.

## Finding Resolution / Re-review

- First review of this build after the earlier UI review in the build log. No earlier finding IDs to carry over.

**Re-review 2026-11-29, commit `d4525f1` on `main`**
- **SEC-002:** Verified closed · API container has an empty owner password (checked inside the running container); `/api/health` shows `row_level_security: on`.
- **SEC-003:** Verified closed · `check_api_account` stops the start with no usable account and warns when running as the owner · `tests/unit/test_database_account.py`, `test_startup_config.py`.
- **SEC-001:** Verified closed · `app/api/body_limit.py` refuses declared and streamed bodies over the limit before the route; rate limit now first in the route; the refusal keeps its CORS header · `test_body_limit.py`, 3 new API tests.
- **CODE-001:** Fixed-pending-verification · the writer closes the SDK stream on early stop (unit tests; SDK 3.60.0 `Stream` has `__enter__`, `__exit__`, `close`). Not observed end to end with a real disconnect.
- **FE-003:** Verified closed · new `stopped` status; checked in the browser (note shown, Listen, Copy and feedback hidden; a normal answer still shows Copy).
- **New, found during the check and fixed:** pressing Stop also submitted the empty form ("Type a question first."), because React turned the Stop button into the submit button during the click. Separate keys fix it; checked in the browser.
- **Gates after the fixes:** backend lint clean, 662 of 662 tests; frontend types and lint clean, 98 of 98 tests; Docker API and frontend rebuilt and healthy.
- All other findings stay Open.

## Recommended Actions

1. Fix SEC-002 and SEC-003 (small compose and startup changes), or state them in the README's production section.
2. Fix FE-003 (a "stopped, not checked" state) and CODE-001 (close the stream).
3. Fix SEC-001 (size cap before parsing, limiter first).
4. Run `npm audit` and `uv pip` audit once and note the result.
5. Low items: leave for production unless time is left.

## Next Step

No blocker for testing or the demo. Route the Medium items to implement if the author wants them fixed, then re-review those paths. Otherwise continue with `test-qa`. This static review is not release approval.
