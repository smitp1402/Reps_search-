// What the page sends when a user rates or corrects an answer.
// Mirrors FeedbackRequest in `backend/app/db/answer_feedback.py`.

import type { AnswerState } from "./answerState";

export const MAX_CORRECTION_CHARS = 1000;

export type Vote = "up" | "down";

export interface FeedbackBody {
  question: string;
  answer: string;
  tier: string | null;
  citations: string[];
  vote: Vote | null;
  correction: string | null;
}

export function feedbackBody(
  question: string,
  answer: AnswerState,
  vote: Vote | null,
  correction: string,
): FeedbackBody {
  const trimmed = correction.trim().slice(0, MAX_CORRECTION_CHARS);
  return {
    question,
    answer: answer.text,
    tier: answer.tier,
    citations: answer.citations.map((citation) => citation.label),
    vote,
    correction: trimmed || null,
  };
}
