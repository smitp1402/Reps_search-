"use client";

import { Search, Square } from "lucide-react";
import { type FormEvent, useEffect, useReducer, useRef, useState } from "react";

import { answerReducer, INITIAL_ANSWER } from "@/lib/answerState";
import { ApiError, getMe, isAbortError, streamSearch } from "@/lib/api";
import type { SelectedUser } from "@/lib/session";
import { starterQuestions } from "@/lib/starters";
import type { Me } from "@/lib/types";

import { AnswerPanel } from "./AnswerPanel";

const MAX_QUERY_CHARS = 500;
const EMPTY_QUERY_MESSAGE = "Type a question first.";
const TOO_LONG_MESSAGE = `The question is too long. The limit is ${MAX_QUERY_CHARS} characters.`;
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

interface SearchSessionProps {
  user: SelectedUser;
}

/**
 * Everything that belongs to one selected user: the question, the answer, the stream.
 * The parent gives this component a new `key` when the user changes, so React throws
 * the old one away: its stream is stopped and no old answer stays on screen.
 */
export function SearchSession({ user }: SearchSessionProps) {
  const [query, setQuery] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  const [answer, dispatch] = useReducer(answerReducer, INITIAL_ANSWER);
  const [me, setMe] = useState<Me | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  const isBusy = answer.status === "waiting" || answer.status === "streaming";

  // Stop a running stream when this user's session ends.
  useEffect(() => () => controllerRef.current?.abort(), []);

  useEffect(() => {
    const controller = new AbortController();
    getMe(user.id, controller.signal)
      .then(setMe)
      .catch(() => {
        // The scope line and the starter questions are extras; search still works.
      });
    return () => controller.abort();
  }, [user.id]);

  async function runSearch(text: string) {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    dispatch({ kind: "start" });
    try {
      for await (const event of streamSearch(
        text,
        user.id,
        controller.signal,
      )) {
        dispatch({ kind: "event", event });
      }
      // A stream that ends without "done" (connection lost) must not stay "busy".
      dispatch({ kind: "stop" });
    } catch (error: unknown) {
      if (isAbortError(error)) {
        return;
      }
      dispatch({
        kind: "fail",
        message: error instanceof ApiError ? error.message : UNEXPECTED_MESSAGE,
      });
    }
  }

  function submit(text: string) {
    const cleaned = text.trim();
    if (!cleaned) {
      setInputError(EMPTY_QUERY_MESSAGE);
      return;
    }
    if (cleaned.length > MAX_QUERY_CHARS) {
      setInputError(TOO_LONG_MESSAGE);
      return;
    }
    setInputError(null);
    void runSearch(cleaned);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submit(query);
  }

  function handleStop() {
    controllerRef.current?.abort();
    dispatch({ kind: "stop" });
  }

  function askStarter(question: string) {
    setQuery(question);
    submit(question);
  }

  const scopeLine = me
    ? me.plays.length > 0
      ? `Searching in ${me.plays.join(", ")} and your own practice history.`
      : "You have no assigned Plays. Only your own practice history is searched."
    : null;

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
            autoComplete="off"
            value={query}
            maxLength={MAX_QUERY_CHARS + 1}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ask about your training content or your practice"
            aria-invalid={inputError !== null}
            aria-describedby={
              inputError ? "query-error" : scopeLine ? "query-scope" : undefined
            }
            className="h-11 min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 text-base transition-colors duration-150 placeholder:text-muted hover:border-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary aria-[invalid=true]:border-danger"
          />
          {isBusy ? (
            <button
              type="button"
              onClick={handleStop}
              className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-border px-5 text-base font-medium transition-colors duration-150 hover:border-danger hover:text-danger focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              <Square className="size-4" aria-hidden="true" />
              Stop
            </button>
          ) : (
            <button
              type="submit"
              className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-base font-medium text-primary-foreground transition-opacity duration-150 hover:opacity-90 active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              <Search className="size-4" aria-hidden="true" />
              Search
            </button>
          )}
        </div>
        {inputError ? (
          <p id="query-error" role="alert" className="text-sm text-danger">
            {inputError}
          </p>
        ) : (
          scopeLine && (
            <p id="query-scope" className="text-sm text-muted">
              {scopeLine}
            </p>
          )
        )}
      </form>

      {answer.status === "idle" && me && (
        <section aria-labelledby="starters" className="flex flex-col gap-2">
          <h2 id="starters" className="text-sm font-semibold">
            Try one of these
          </h2>
          <ul className="flex flex-col gap-2">
            {starterQuestions(me).map((question) => (
              <li key={question}>
                <button
                  type="button"
                  onClick={() => askStarter(question)}
                  className="w-full rounded-lg border border-border bg-surface px-4 py-3 text-left text-base transition-colors duration-150 hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  {question}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <AnswerPanel answer={answer} userId={user.id} />
    </div>
  );
}
