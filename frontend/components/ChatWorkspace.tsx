"use client";

import { Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { AnswerAction } from "@/lib/answerState";
import { ApiError, getMe, isAbortError, streamSearch } from "@/lib/api";
import { firstName } from "@/lib/people";
import type { SelectedUser } from "@/lib/session";
import { starterQuestions, suggestedQuestions } from "@/lib/starters";
import { useVoiceInput } from "@/lib/useVoiceInput";
import {
  type ChatSession,
  clearOpenSession,
  newSessionId,
  openSessionId,
  parseSessions,
  readSessionsRaw,
  sessionFrom,
  setOpenSession,
  storeSession,
} from "@/lib/sessions";
import { addTurn, type Turn, updateTurn } from "@/lib/thread";
import { CARD, FOCUS_RING } from "@/lib/ui";
import { useSessions } from "@/lib/useSessions";
import { useLoad } from "@/lib/useLoad";
import {
  useSpeech,
  useSpeechSupported,
  useVoiceSettings,
} from "@/lib/useVoice";

import { AnswerPanel, type ListenControl } from "./AnswerPanel";
import { AppShell } from "./AppShell";
import { Composer } from "./Composer";
import { OrbWave } from "./Orb";
import { RecommendationCards } from "./RecommendationCards";
import { SourcesPanel } from "./SourcesPanel";

const MAX_QUERY_CHARS = 500;
const EMPTY_QUERY_MESSAGE = "Type a question first.";
const TOO_LONG_MESSAGE = `The question is too long. The limit is ${MAX_QUERY_CHARS} characters.`;
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

interface ChatWorkspaceProps {
  user: SelectedUser;
}

/** The session the page starts with: the one that was open for this user, or a new, empty one. */
function firstSession(userId: string): ChatSession {
  const wanted = openSessionId(userId);
  const saved = wanted
    ? parseSessions(readSessionsRaw(userId)).find((item) => item.id === wanted)
    : undefined;
  return saved ?? sessionFrom(newSessionId(), Date.now(), []);
}

/**
 * Everything that belongs to one selected user: the questions, the answers, the stream.
 * The parent gives this component a new `key` when the user changes, so React throws
 * the old one away: its stream is stopped and no old answer stays on screen.
 *
 * Earlier questions and answers stay on the page, but every question is still sent on
 * its own: the search does not read the earlier ones.
 */
export function ChatWorkspace({ user }: ChatWorkspaceProps) {
  const [query, setQuery] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  // The session on screen. Its id and start time stay the same while questions are added.
  const [session, setSession] = useState(() => firstSession(user.id));
  const [turns, setTurns] = useState<Turn[]>(session.turns);
  // The answer whose sources are in the right panel. Null means the newest one.
  const [chosenId, setChosenId] = useState<number | null>(null);
  // The answer that is read aloud now.
  const [spokenId, setSpokenId] = useState<number | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  // The Play list and the starter questions are extras; search works without them.
  const meLoad = useLoad(user.id, (signal) => getMe(user.id, signal));
  const me = meLoad.state.status === "ready" ? meLoad.state.data : null;
  const sessions = useSessions(user.id);

  const voice = useVoiceSettings();
  const speechSupported = useSpeechSupported();
  const speech = useSpeech(voice);

  const latest = turns.at(-1) ?? null;
  const isBusy =
    latest?.answer.status === "waiting" ||
    latest?.answer.status === "streaming";
  const shown = turns.find((turn) => turn.id === chosenId) ?? latest;
  const hasSources = (shown?.answer.citations.length ?? 0) > 0;

  // Stop a running stream when this user's session ends.
  useEffect(() => () => controllerRef.current?.abort(), []);

  // Save the session whenever an answer is complete, so the menu can show it again later.
  // Not while text is still arriving: that would write to storage on every word.
  useEffect(() => {
    setOpenSession(user.id, session.id);
    if (turns.length > 0 && !isBusy) {
      storeSession(user.id, sessionFrom(session.id, session.startedAt, turns));
    }
  }, [user.id, session.id, session.startedAt, turns, isBusy]);

  // Leaving the page in the middle of an answer: keep what arrived so far.
  const latestTurns = useRef(turns);
  useEffect(() => {
    latestTurns.current = turns;
  });
  useEffect(
    () => () => {
      if (latestTurns.current.length > 0) {
        storeSession(
          user.id,
          sessionFrom(session.id, session.startedAt, latestTurns.current),
        );
      }
    },
    [user.id, session.id, session.startedAt],
  );

  // Keep the newest question and the growing answer in view.
  const latestId = latest?.id ?? null;
  const latestLength = latest?.answer.text.length ?? 0;
  useEffect(() => {
    if (latestId !== null) {
      endRef.current?.scrollIntoView({ block: "end" });
    }
  }, [latestId, latestLength]);

  /**
   * Sends one question and applies each stream event to its own turn as it arrives.
   * A newer question, a stop or leaving the page aborts the running request.
   */
  async function runSearch(text: string) {
    controllerRef.current?.abort();
    speech.stop();
    const controller = new AbortController();
    controllerRef.current = controller;
    const next = addTurn(turns, text);
    const id = next[next.length - 1].id;
    const apply = (action: AnswerAction) =>
      setTurns((current) => updateTurn(current, id, action));
    setTurns(next);
    setChosenId(null);
    try {
      for await (const event of streamSearch(
        text,
        user.id,
        controller.signal,
      )) {
        apply({ kind: "event", event });
      }
      // A stream that ends without "done" (connection lost) must not stay "busy".
      apply({ kind: "stop" });
    } catch (error: unknown) {
      if (isAbortError(error)) {
        return;
      }
      apply({
        kind: "fail",
        message: error instanceof ApiError ? error.message : UNEXPECTED_MESSAGE,
      });
    }
  }

  /** Checks the text in the browser (the server checks it again), then searches. */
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

  // A spoken question is searched as soon as it is turned into text.
  const speechInput = useVoiceInput(user.id, submit);
  // While the microphone is on, the page shows only the wave.
  const voiceActive = speechInput.status !== "idle";

  function handleStop() {
    controllerRef.current?.abort();
    if (latest) {
      setTurns((current) => updateTurn(current, latest.id, { kind: "stop" }));
    }
  }

  /** Leaves the session on screen (it is saved) and shows another one. Nothing is asked. */
  function show(next: ChatSession) {
    controllerRef.current?.abort();
    speech.stop();
    if (turns.length > 0) {
      storeSession(user.id, sessionFrom(session.id, session.startedAt, turns));
    }
    setSession(next);
    setTurns(next.turns);
    setChosenId(null);
    setQuery("");
    setInputError(null);
  }

  function handleNewSession() {
    clearOpenSession();
    show(sessionFrom(newSessionId(), Date.now(), []));
    inputRef.current?.focus();
  }

  function handleOpenSession(sessionId: string) {
    const saved = sessions.find((item) => item.id === sessionId);
    if (saved && saved.id !== session.id) {
      show(saved);
    }
  }

  // Offered under the newest answer once it is complete. Nothing already asked here is repeated.
  const suggestions =
    me && latest && !isBusy && !voiceActive
      ? suggestedQuestions(
          me,
          turns.map((turn) => turn.question),
        )
      : [];

  const scopeLine = me
    ? me.plays.length > 0
      ? `Searching in ${me.plays.join(", ")} and your own practice history.`
      : "You have no assigned Plays. Only your own practice history is searched."
    : null;

  function listenFor(turn: Turn): ListenControl | null {
    if (!speechSupported || !voice.enabled) {
      return null;
    }
    return {
      speaking: speech.speaking && spokenId === turn.id,
      failed: speech.failed && spokenId === turn.id,
      onListen: () => {
        setSpokenId(turn.id);
        speech.speak(turn.answer.text);
      },
      onStop: speech.stop,
    };
  }

  return (
    <AppShell
      active="search"
      user={user}
      plays={me ? me.plays : null}
      sessions={sessions}
      currentSessionId={session.id}
      onOpenSession={handleOpenSession}
      onNewSession={handleNewSession}
    >
      <div className="flex min-h-0 flex-1 flex-col gap-4 xl:flex-row">
        <main className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col gap-4">
          <div className="flex min-h-0 flex-1 flex-col gap-5 px-1 pt-2 lg:overflow-y-auto lg:pb-2">
            {turns.length === 0 ? (
              <div className="flex flex-1 flex-col items-center justify-center gap-5 py-8">
                <span
                  className="inline-flex origin-center transition-transform duration-100"
                  style={
                    voiceActive
                      ? { transform: `scale(${1.1 + speechInput.level * 0.6})` }
                      : undefined
                  }
                >
                  <OrbWave
                    className="w-44 sm:w-64"
                    state={
                      speechInput.status === "listening"
                        ? "speaking"
                        : speechInput.status === "transcribing"
                          ? "thinking"
                          : "idle"
                    }
                  />
                </span>
                {!voiceActive && (
                  <>
                    <div className="flex flex-col items-center gap-1.5 text-center">
                      <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
                        Hi {firstName(user.displayName)}. What do you want to
                        know?
                      </h1>
                      <p className="text-sm text-muted">
                        Each question is answered on its own, from your
                        materials.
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
                  </>
                )}
              </div>
            ) : (
              <>
                <h1 className="sr-only">Your questions and answers</h1>
                {turns.map((turn) => (
                  <section
                    key={turn.id}
                    aria-label={`Question: ${turn.question}`}
                    className="flex flex-col gap-5"
                  >
                    <h2 className="max-w-[85%] animate-fade-up self-end break-words rounded-2xl rounded-br-sm bg-ink px-4 py-2.5 text-base font-medium text-ink-foreground">
                      {turn.question}
                    </h2>
                    <AnswerPanel
                      answer={turn.answer}
                      listen={listenFor(turn)}
                      selected={turn.id === shown?.id}
                      onShowSources={() => setChosenId(turn.id)}
                      feedback={{ question: turn.question, userId: user.id }}
                    />
                    {turn.answer.status === "done" && (
                      <RecommendationCards
                        items={turn.answer.recommendations}
                        userId={user.id}
                      />
                    )}
                  </section>
                ))}
                {suggestions.length > 0 && (
                  <section
                    aria-labelledby="suggested-title"
                    className="flex animate-fade-up flex-col gap-2 sm:pl-12"
                  >
                    <h2
                      id="suggested-title"
                      className="text-xs font-semibold uppercase tracking-widest text-muted"
                    >
                      Suggested questions
                    </h2>
                    <ul className="flex flex-wrap gap-2">
                      {suggestions.map((question) => (
                        <li key={question}>
                          <button
                            type="button"
                            onClick={() => submit(question)}
                            className={`group inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3.5 py-2 text-left text-sm transition-colors duration-150 hover:border-primary hover:text-primary active:opacity-80 ${FOCUS_RING}`}
                          >
                            <Sparkles
                              className="size-3.5 shrink-0 text-primary transition-transform duration-200 group-hover:rotate-12 group-hover:scale-125"
                              aria-hidden="true"
                            />
                            {question}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}
                <div ref={endRef} aria-hidden="true" />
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
              voice={speechInput}
            />
          </div>
        </main>

        {/* On wide screens the sources panel keeps its place once a question is asked, so
            the chat column does not jump while a new answer has no sources yet. On small
            screens it shows only when there are sources, because it sits below the chat. */}
        {shown && (
          <aside
            className={`${hasSources ? "flex" : "hidden xl:flex"} shrink-0 flex-col xl:min-h-0 xl:w-88`}
          >
            <SourcesPanel
              key={hasSources ? shown.id : "empty"}
              citations={shown.answer.citations}
              userId={user.id}
              question={hasSources && turns.length > 1 ? shown.question : null}
            />
          </aside>
        )}
      </div>
    </AppShell>
  );
}
