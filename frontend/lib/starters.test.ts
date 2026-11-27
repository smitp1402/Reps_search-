import { describe, expect, it } from "vitest";

import { MAX_STARTERS, starterQuestions } from "./starters";

describe("starterQuestions", () => {
  it("uses the user's own Play and their scores", () => {
    expect(
      starterQuestions({
        plays: ["GridMaster: Powering the Machine"],
        submissions: 1,
      }),
    ).toEqual([
      "What are the key selling points of GridMaster?",
      "What's my average score?",
      "What Plays am I assigned?",
    ]);
  });

  it("does not offer a score question without submissions", () => {
    const questions = starterQuestions({
      plays: ["Somnirel: Sleep Science"],
      submissions: 0,
    });

    expect(questions).not.toContain("What's my average score?");
    expect(questions).toHaveLength(MAX_STARTERS);
  });

  it("gives general sales examples to a user without Plays", () => {
    const questions = starterQuestions({ plays: [], submissions: 0 });

    expect(questions).toHaveLength(MAX_STARTERS);
    expect(questions[0]).toBe("How do I handle price objections?");
    expect(questions.join(" ")).not.toMatch(/Plays am I assigned/);
  });

  it("never returns more than three", () => {
    expect(
      starterQuestions({ plays: ["A: x", "B: y", "C: z"], submissions: 4 }),
    ).toHaveLength(MAX_STARTERS);
  });
});
