// The questions and answers shown on the chat page, oldest first.
// Kept in memory only, for one user at a time: it survives a visit to the settings page,
// and it is gone after a reload or when another user is chosen.

import {
  type AnswerAction,
  answerReducer,
  type AnswerState,
  INITIAL_ANSWER,
} from "./answerState";

export interface Turn {
  id: number;
  question: string;
  answer: AnswerState;
}

export const MAX_TURNS = 20;

/** A turn that was still loading counts as stopped. Used when a newer question starts. */
export function settle(turns: readonly Turn[]): Turn[] {
  return turns.map((turn) => ({
    ...turn,
    answer: answerReducer(turn.answer, { kind: "stop" }),
  }));
}

/** Adds a new, loading turn at the end. The oldest turns fall away past the limit. */
export function addTurn(turns: readonly Turn[], question: string): Turn[] {
  const id = turns.reduce((highest, turn) => Math.max(highest, turn.id), 0) + 1;
  const started = answerReducer(INITIAL_ANSWER, { kind: "start" });
  return [...settle(turns), { id, question, answer: started }].slice(
    -MAX_TURNS,
  );
}

/** Applies one answer change to the turn with this id. Other turns stay as they are. */
export function updateTurn(
  turns: readonly Turn[],
  id: number,
  action: AnswerAction,
): Turn[] {
  return turns.map((turn) =>
    turn.id === id
      ? { ...turn, answer: answerReducer(turn.answer, action) }
      : turn,
  );
}

let kept: { userId: string; turns: Turn[] } | null = null;

export function keepThread(userId: string, turns: readonly Turn[]): void {
  kept = { userId, turns: settle(turns) };
}

/** The kept turns of this user. Turns kept for anyone else are thrown away. */
export function restoreThread(userId: string): Turn[] {
  if (kept && kept.userId !== userId) {
    kept = null;
  }
  return kept ? kept.turns : [];
}

export function clearThread(): void {
  kept = null;
}
