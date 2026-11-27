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
