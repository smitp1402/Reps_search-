// Starter questions for the empty search page.
// They are built only from what the selected user may see: their own Play titles
// and whether they have practice submissions.

import type { Me } from "./types";

export const MAX_STARTERS = 3;

const GENERAL_STARTERS: readonly string[] = [
  "How do I handle price objections?",
  "How can I open a first meeting well?",
  "How should I follow up after a demo?",
];

/** "Amproxin: Antibiotic Excellence" -> "Amproxin" */
function shortName(playTitle: string): string {
  return playTitle.split(":")[0].trim();
}

export function starterQuestions(
  me: Pick<Me, "plays" | "submissions">,
): string[] {
  const questions: string[] = me.plays
    .slice(0, 2)
    .map((title) => `What are the key selling points of ${shortName(title)}?`);
  if (me.submissions > 0) {
    questions.push("What's my average score?");
  }
  if (me.plays.length > 0) {
    questions.push("What Plays am I assigned?");
  }
  for (const general of GENERAL_STARTERS) {
    if (questions.length >= MAX_STARTERS) {
      break;
    }
    questions.push(general);
  }
  return questions.slice(0, MAX_STARTERS);
}

export const MAX_SUGGESTIONS = 3;

const MORE_GENERAL: readonly string[] = [
  "How do I keep a customer's attention in the first minute?",
  "How do I close a meeting with a clear next step?",
];

/**
 * Questions offered under an answer. Like the starters, they are built by code from
 * what the user may see (their Plays, their practice) and are not written by the AI.
 * Questions that were already asked are left out; when nothing is left, the list is empty.
 */
export function suggestedQuestions(
  me: Pick<Me, "plays" | "submissions">,
  asked: readonly string[],
): string[] {
  const pool: string[] = [];
  for (const title of me.plays) {
    pool.push(`What are the key selling points of ${shortName(title)}?`);
  }
  if (me.submissions > 0) {
    pool.push("What's my average score?");
    pool.push("What feedback did my coach give me?");
  }
  for (const title of me.plays) {
    pool.push(`What numbers should I remember about ${shortName(title)}?`);
  }
  if (me.plays.length > 0) {
    pool.push("What Plays am I assigned?");
  }
  if (me.submissions > 0) {
    pool.push("What should I improve in my next pitch?");
  }
  pool.push(...GENERAL_STARTERS, ...MORE_GENERAL);

  const seen = new Set(asked.map((question) => question.trim().toLowerCase()));
  const suggestions: string[] = [];
  for (const question of pool) {
    const key = question.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      suggestions.push(question);
    }
    if (suggestions.length >= MAX_SUGGESTIONS) {
      break;
    }
  }
  return suggestions;
}
