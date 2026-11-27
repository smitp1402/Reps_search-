// The questions asked in this browser tab, newest first, kept per user.
// Only the question text is kept, never an answer: clicking an old question asks it
// again, so the access check runs again and nothing old is shown.

export const MAX_HISTORY = 12;
const STORAGE_PREFIX = "reps.history.";

/** Puts the question on top. The same question (ignoring case) is not listed twice. */
export function addQuestion(
  history: readonly string[],
  question: string,
): string[] {
  const cleaned = question.trim();
  if (!cleaned) {
    return [...history];
  }
  const key = cleaned.toLowerCase();
  const rest = history.filter((item) => item.toLowerCase() !== key);
  return [cleaned, ...rest].slice(0, MAX_HISTORY);
}

/** Reads a stored list. Anything unexpected in storage counts as "no history". */
export function parseHistory(raw: string | null): string[] {
  if (!raw) {
    return [];
  }
  try {
    const value: unknown = JSON.parse(raw);
    if (!Array.isArray(value)) {
      return [];
    }
    return value
      .filter((item): item is string => typeof item === "string" && item !== "")
      .slice(0, MAX_HISTORY);
  } catch {
    return [];
  }
}

const listeners = new Set<() => void>();

export function subscribeHistory(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The raw stored text. A string, so React can compare snapshots cheaply. */
export function readHistoryRaw(userId: string): string | null {
  return window.sessionStorage.getItem(STORAGE_PREFIX + userId);
}

export function rememberQuestion(userId: string, question: string): void {
  const next = addQuestion(parseHistory(readHistoryRaw(userId)), question);
  window.sessionStorage.setItem(STORAGE_PREFIX + userId, JSON.stringify(next));
  for (const listener of listeners) {
    listener();
  }
}

/** Forgets this user's questions in this tab. Used by "Log out". */
export function forgetHistory(userId: string): void {
  window.sessionStorage.removeItem(STORAGE_PREFIX + userId);
  for (const listener of listeners) {
    listener();
  }
}

// A question chosen on another page (onboarding, settings) that the chat page should ask
// when it opens. Kept in memory only, with the user it belongs to.
let pending: { userId: string; question: string } | null = null;

export function setPendingQuestion(userId: string, question: string): void {
  pending = { userId, question };
}

/** Returns the waiting question once, and only to the user it was chosen for. */
export function takePendingQuestion(userId: string): string | null {
  const waiting = pending;
  pending = null;
  return waiting && waiting.userId === userId ? waiting.question : null;
}
