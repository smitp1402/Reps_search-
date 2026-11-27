"use client";

import { type FormEvent, useEffect, useReducer, useRef, useState } from "react";

import { answerReducer, INITIAL_ANSWER } from "@/lib/answerState";
import { ApiError, isAbortError, streamSearch } from "@/lib/api";

const MAX_QUERY_CHARS = 500;
const EMPTY_QUERY_MESSAGE = "Type a question first.";
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

export function StreamDemo() {
  const [query, setQuery] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  const [answer, dispatch] = useReducer(answerReducer, INITIAL_ANSWER);
  const controllerRef = useRef<AbortController | null>(null);

  const isBusy = answer.status === "waiting" || answer.status === "streaming";

  // Stop any running stream when the page is left.
  useEffect(() => () => controllerRef.current?.abort(), []);

  async function runSearch(text: string) {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    dispatch({ kind: "start" });

    try {
      for await (const event of streamSearch(text, controller.signal)) {
        dispatch({ kind: "event", event });
      }
    } catch (error: unknown) {
      if (isAbortError(error)) {
        return;
      }
      const message = error instanceof ApiError ? error.message : UNEXPECTED_MESSAGE;
      dispatch({ kind: "fail", message });
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = query.trim();
    if (!text) {
      setInputError(EMPTY_QUERY_MESSAGE);
      return;
    }
    setInputError(null);
    void runSearch(text);
  }

  function handleStop() {
    controllerRef.current?.abort();
    dispatch({ kind: "stop" });
  }

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-2">
        <label htmlFor="query" className="text-sm font-medium">
          Your question
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id="query"
            name="query"
            type="text"
            value={query}
            maxLength={MAX_QUERY_CHARS}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Type anything to see the fake answer stream"
            aria-invalid={inputError !== null}
            aria-describedby={inputError ? "query-error" : undefined}
            className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-base
              transition-colors duration-150 placeholder:text-muted
              hover:border-muted focus-visible:outline-2 focus-visible:outline-offset-2
              focus-visible:outline-primary aria-invalid:border-danger"
          />
          {isBusy ? (
            <button
              type="button"
              onClick={handleStop}
              className="rounded-lg border border-border bg-surface px-4 py-2 font-medium
                transition-colors duration-150 hover:border-muted active:bg-background
                focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              Stop
            </button>
          ) : (
            <button
              type="submit"
              className="rounded-lg bg-primary px-4 py-2 font-medium text-primary-foreground
                transition-opacity duration-150 hover:opacity-90 active:opacity-80
                focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              Search
            </button>
          )}
        </div>
        {inputError && (
          <p id="query-error" role="alert" className="text-sm text-danger">
            {inputError}
          </p>
        )}
      </form>

      <section aria-label="Answer" className="flex flex-col gap-4">
        {answer.status === "idle" && (
          <p className="text-muted">No answer yet. Ask a question to start.</p>
        )}

        {answer.status === "waiting" && (
          <div role="status" aria-label="Loading the answer" className="flex flex-col gap-2">
            <div className="h-4 w-11/12 animate-pulse rounded bg-border" />
            <div className="h-4 w-9/12 animate-pulse rounded bg-border" />
            <div className="h-4 w-7/12 animate-pulse rounded bg-border" />
          </div>
        )}

        {answer.text && (
          <p aria-live="polite" className="whitespace-pre-wrap break-words leading-relaxed">
            {answer.text}
            {answer.status === "streaming" && (
              <span aria-hidden="true" className="ml-0.5 inline-block animate-pulse">
                ▍
              </span>
            )}
          </p>
        )}

        {answer.error && (
          <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-danger">
            {answer.error}
          </p>
        )}

        {answer.citations.length > 0 && (
          <div className="flex flex-col gap-2">
            <h2 className="text-sm font-medium text-muted">Sources</h2>
            <ul className="flex flex-col gap-2">
              {answer.citations.map((citation) => (
                <li
                  key={citation.index}
                  className="break-words rounded-lg border border-border bg-surface px-3 py-2 text-sm"
                >
                  <span className="font-medium">[{citation.index}]</span> {citation.file_name}
                  <span className="text-muted"> · {citation.location}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {answer.trace.length > 0 && (
          <details className="rounded-lg border border-border px-3 py-2 text-sm">
            <summary
              className="cursor-pointer font-medium focus-visible:outline-2
                focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              How this answer was made
            </summary>
            <ol className="mt-2 flex list-decimal flex-col gap-1 pl-5 text-muted">
              {answer.trace.map((step, index) => (
                <li key={`${step.step}-${index}`}>
                  <span className="font-medium text-foreground">{step.step}:</span> {step.detail}
                </li>
              ))}
            </ol>
          </details>
        )}
      </section>
    </div>
  );
}
