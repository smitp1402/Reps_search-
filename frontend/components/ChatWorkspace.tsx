"use client";

import { useEffect, useReducer, useRef, useState } from "react";

import { answerReducer, INITIAL_ANSWER } from "@/lib/answerState";
import { ApiError, getMe, isAbortError, streamSearch } from "@/lib/api";
import { rememberQuestion, takePendingQuestion } from "@/lib/history";
import { firstName } from "@/lib/people";
import type { SelectedUser } from "@/lib/session";
import { starterQuestions } from "@/lib/starters";
import { CARD, FOCUS_RING } from "@/lib/ui";
import { useHistory } from "@/lib/useHistory";
import { useLoad } from "@/lib/useLoad";
import {
  useSpeech,
  useSpeechSupported,
  useVoiceSettings,
} from "@/lib/useVoice";

import { AnswerPanel, type ListenControl } from "./AnswerPanel";
import { AppShell } from "./AppShell";
import { Composer } from "./Composer";
import { OrbGlow } from "./Orb";
import { SourcesPanel } from "./SourcesPanel";

const MAX_QUERY_CHARS = 500;
const EMPTY_QUERY_MESSAGE = "Type a question first.";
const TOO_LONG_MESSAGE = `The question is too long. The limit is ${MAX_QUERY_CHARS} characters.`;
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

interface ChatWorkspaceProps {
  user: SelectedUser;
}

/**
 * Everything that belongs to one selected user: the question, the answer, the stream.
 * The parent gives this component a new `key` when the user changes, so React throws
 * the old one away: its stream is stopped and no old answer stays on screen.
 */
export function ChatWorkspace({ user }: ChatWorkspaceProps) {
  const [query, setQuery] = useState("");
  const [asked, setAsked] = useState<string | null>(null);
  const [inputError, setInputError] = useState<string | null>(null);
  const [answer, dispatch] = useReducer(answerReducer, INITIAL_ANSWER);
  const controllerRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  // The Play list and the starter questions are extras; search works without them.
  const meLoad = useLoad(user.id, (signal) => getMe(user.id, signal));
  const me = meLoad.state.status === "ready" ? meLoad.state.data : null;
  const history = useHistory(user.id);

  const voice = useVoiceSettings();
  const speechSupported = useSpeechSupported();
  const speech = useSpeech(voice);

  const isBusy = answer.status === "waiting" || answer.status === "streaming";

  // Stop a running stream when this user's session ends.
  useEffect(() => () => controllerRef.current?.abort(), []);

  async function runSearch(text: string) {
    controllerRef.current?.abort();
    speech.stop();
    const controller = new AbortController();
    controllerRef.current = controller;
    setAsked(text);
    rememberQuestion(user.id, text);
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
    setQuery("");
    void runSearch(cleaned);
  }

  // A question chosen on onboarding or on the settings page is asked once this page opens.
  // The short timer keeps it to one request when React mounts the page twice in development.
  const submitRef = useRef(submit);
  useEffect(() => {
    submitRef.current = submit;
  });
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const waiting = takePendingQuestion(user.id);
      if (waiting) {
        submitRef.current(waiting);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [user.id]);

  function handleStop() {
    controllerRef.current?.abort();
    dispatch({ kind: "stop" });
  }

  function handleNewQuestion() {
    controllerRef.current?.abort();
    speech.stop();
    dispatch({ kind: "reset" });
    setAsked(null);
    setQuery("");
    setInputError(null);
    inputRef.current?.focus();
  }

  const scopeLine = me
    ? me.plays.length > 0
      ? `Searching in ${me.plays.join(", ")} and your own practice history.`
      : "You have no assigned Plays. Only your own practice history is searched."
    : null;

  const listen: ListenControl | null =
    speechSupported && voice.enabled
      ? {
          speaking: speech.speaking,
          failed: speech.failed,
          onListen: () => speech.speak(answer.text),
          onStop: speech.stop,
        }
      : null;

  return (
    <AppShell
      active="search"
      user={user}
      plays={me ? me.plays : null}
      history={history}
      currentQuestion={asked ?? undefined}
      onAsk={submit}
      onNewQuestion={handleNewQuestion}
    >
      <div className="flex min-h-0 flex-1 flex-col gap-4 xl:flex-row">
        <main className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col gap-4">
          <div className="flex min-h-0 flex-1 flex-col gap-5 px-1 pt-2 lg:overflow-y-auto lg:pb-2">
            {asked === null ? (
              <div className="flex flex-1 flex-col items-center justify-center gap-5 py-8">
                <OrbGlow className="size-28 sm:size-40" />
                <div className="flex flex-col items-center gap-1.5 text-center">
                  <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
                    Hi {firstName(user.displayName)}. What do you want to know?
                  </h1>
                  <p className="text-sm text-muted">
                    Each question is answered on its own, from your materials.
                  </p>
                </div>
                {me && (
                  <ul
                    className="flex w-full max-w-xl flex-col gap-2.5"
                    aria-label="Questions to try"
                  >
                    {starterQuestions(me).map((question) => (
                      <li key={question}>
                        <button
                          type="button"
                          onClick={() => submit(question)}
                          className={`${CARD} w-full rounded-xl px-4 py-3 text-left text-base transition-colors duration-150 hover:border-primary hover:text-primary active:opacity-80 ${FOCUS_RING}`}
                        >
                          {question}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ) : (
              <>
                <h1 className="max-w-[85%] animate-fade-up self-end break-words rounded-2xl rounded-br-sm bg-ink px-4 py-2.5 text-base font-medium text-ink-foreground">
                  {asked}
                </h1>
                <AnswerPanel answer={answer} listen={listen} />
              </>
            )}
          </div>

          <div className="sticky bottom-0 -mx-1 rounded-t-2xl bg-background/85 px-1 pb-3 pt-1 backdrop-blur lg:static lg:mx-0 lg:bg-transparent lg:p-0 lg:backdrop-blur-none">
            <Composer
              value={query}
              onChange={setQuery}
              onSubmit={() => submit(query)}
              onStop={handleStop}
              busy={isBusy}
              error={inputError}
              hint={scopeLine}
              maxLength={MAX_QUERY_CHARS + 1}
              inputRef={inputRef}
            />
          </div>
        </main>

        <aside className="flex shrink-0 flex-col xl:min-h-0 xl:w-88">
          <SourcesPanel citations={answer.citations} userId={user.id} />
        </aside>
      </div>
    </AppShell>
  );
}
