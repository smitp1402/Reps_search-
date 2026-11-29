// Earlier chat sessions of one user, newest first, with their questions and answers.
// A click on a session in the menu shows it again exactly as it was; nothing is asked again.
//
// Kept in this browser tab only (sessionStorage), per user. "Log out" removes them, and
// they are gone when the tab closes. A saved answer is a copy from the time it was given:
// it is not checked against the user's access again when it is shown.

import type { AnswerState, AnswerStatus } from "./answerState";
import { settle, type Turn } from "./thread";
import type { CitationEvent, Recommendation, TraceEvent } from "./types";

export interface ChatSession {
  id: string;
  /** The first question of the session. */
  title: string;
  /** When the session started, in milliseconds. */
  startedAt: number;
  turns: Turn[];
}

export const MAX_SESSIONS = 15;
const STORAGE_PREFIX = "reps.sessions.";
const STATUSES: readonly AnswerStatus[] = [
  "idle",
  "waiting",
  "streaming",
  "done",
  "stopped",
  "error",
];

export function newSessionId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

/** A session ready to be stored. A turn that was still loading counts as stopped. */
export function sessionFrom(
  id: string,
  startedAt: number,
  turns: readonly Turn[],
): ChatSession {
  return {
    id,
    title: turns[0]?.question ?? "",
    startedAt,
    turns: settle(turns),
  };
}

/** Replaces the session with the same id in its place, or puts a new one on top. */
export function upsertSession(
  sessions: readonly ChatSession[],
  session: ChatSession,
): ChatSession[] {
  const known = sessions.some((item) => item.id === session.id);
  const next = known
    ? sessions.map((item) => (item.id === session.id ? session : item))
    : [session, ...sessions];
  return next.slice(0, MAX_SESSIONS);
}

// --- reading stored data: nothing from storage is trusted without a check ---

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isText(value: unknown): value is string {
  return typeof value === "string";
}

function isCitation(value: unknown): value is CitationEvent {
  return (
    isRecord(value) &&
    typeof value.index === "number" &&
    isText(value.file_name) &&
    isText(value.location) &&
    isText(value.kind) &&
    isText(value.label) &&
    (value.asset_id === null || isText(value.asset_id)) &&
    typeof value.has_file === "boolean" &&
    typeof value.has_thumbnail === "boolean" &&
    // Missing in answers saved before pages and texts were sent.
    (value.page === undefined ||
      value.page === null ||
      typeof value.page === "number") &&
    (value.excerpt === undefined || isText(value.excerpt))
  );
}

function isTrace(value: unknown): value is TraceEvent {
  return isRecord(value) && isText(value.step) && isText(value.detail);
}

function isRecommendation(value: unknown): value is Recommendation {
  return (
    isRecord(value) &&
    isText(value.rep_id) &&
    isText(value.title) &&
    isText(value.play_title) &&
    (value.rep_type === "watch" || value.rep_type === "practice") &&
    isText(value.reason) &&
    isText(value.task) &&
    (value.asset_id === null || isText(value.asset_id)) &&
    typeof value.has_file === "boolean" &&
    typeof value.has_thumbnail === "boolean"
  );
}

function isAnswer(value: unknown): value is AnswerState {
  return (
    isRecord(value) &&
    STATUSES.includes(value.status as AnswerStatus) &&
    isText(value.text) &&
    Array.isArray(value.citations) &&
    value.citations.every(isCitation) &&
    Array.isArray(value.trace) &&
    value.trace.every(isTrace) &&
    // Missing in sessions saved before recommendations existed.
    (value.recommendations === undefined ||
      (Array.isArray(value.recommendations) &&
        value.recommendations.every(isRecommendation))) &&
    (value.error === null || isText(value.error)) &&
    (value.tier === null || isText(value.tier))
  );
}

function isTurn(value: unknown): value is Turn {
  return (
    isRecord(value) &&
    typeof value.id === "number" &&
    isText(value.question) &&
    isAnswer(value.answer)
  );
}

function toSession(value: unknown): ChatSession | null {
  if (
    !isRecord(value) ||
    !isText(value.id) ||
    !isText(value.title) ||
    typeof value.startedAt !== "number" ||
    !Array.isArray(value.turns) ||
    value.turns.length === 0 ||
    !value.turns.every(isTurn)
  ) {
    return null;
  }
  return sessionFrom(
    value.id,
    value.startedAt,
    value.turns.map(withRecommendations),
  );
}

function withRecommendations(turn: Turn): Turn {
  const recommendations = turn.answer.recommendations ?? [];
  return { ...turn, answer: { ...turn.answer, recommendations } };
}

/** Reads the stored list. Anything without the expected shape is dropped. */
export function parseSessions(raw: string | null): ChatSession[] {
  if (!raw) {
    return [];
  }
  try {
    const value: unknown = JSON.parse(raw);
    if (!Array.isArray(value)) {
      return [];
    }
    return value
      .map(toSession)
      .filter((session): session is ChatSession => session !== null)
      .slice(0, MAX_SESSIONS);
  } catch {
    return [];
  }
}

// --- the store in the browser tab ---

const listeners = new Set<() => void>();

function notify(): void {
  for (const listener of listeners) {
    listener();
  }
}

export function subscribeSessions(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The raw stored text. A string, so React can compare snapshots cheaply. */
export function readSessionsRaw(userId: string): string | null {
  return window.sessionStorage.getItem(STORAGE_PREFIX + userId);
}

export function storeSession(userId: string, session: ChatSession): void {
  const next = upsertSession(parseSessions(readSessionsRaw(userId)), session);
  try {
    window.sessionStorage.setItem(
      STORAGE_PREFIX + userId,
      JSON.stringify(next),
    );
  } catch {
    // Storage is full or blocked: the session then stays on screen only.
    return;
  }
  notify();
}

/** Forgets every session of this user in this tab. Used by "Log out". */
export function forgetSessions(userId: string): void {
  window.sessionStorage.removeItem(STORAGE_PREFIX + userId);
  if (open?.userId === userId) {
    open = null;
  }
  notify();
}

// Which session the chat page should show for which user. Memory only. Set when a
// session is opened or continued, so a visit to the settings page comes back to it.
let open: { userId: string; sessionId: string } | null = null;

export function setOpenSession(userId: string, sessionId: string): void {
  open = { userId, sessionId };
}

export function clearOpenSession(): void {
  open = null;
}

/** The id of the session to show. Never the one that was opened by another user. */
export function openSessionId(userId: string): string | null {
  return open && open.userId === userId ? open.sessionId : null;
}
