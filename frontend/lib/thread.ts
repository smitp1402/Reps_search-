// The questions and answers of one chat session, oldest first.
// Sessions are stored by `sessions.ts`; this file only changes the list.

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
