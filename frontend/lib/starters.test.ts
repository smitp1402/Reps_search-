import { describe, expect, it } from "vitest";

import {
  MAX_STARTERS,
  MAX_SUGGESTIONS,
  starterQuestions,
  suggestedQuestions,
} from "./starters";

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

describe("suggestedQuestions", () => {
  const me = { plays: ["GridMaster: Powering the Machine"], submissions: 1 };

  it("offers questions that were not asked yet", () => {
    const suggestions = suggestedQuestions(me, ["What's my average score?"]);

    expect(suggestions).toHaveLength(MAX_SUGGESTIONS);
    expect(suggestions).not.toContain("What's my average score?");
    expect(new Set(suggestions).size).toBe(suggestions.length);
  });

  it("ignores case and spaces when comparing with asked questions", () => {
    const suggestions = suggestedQuestions(me, [
      "  WHAT'S MY AVERAGE SCORE?  ",
    ]);

    expect(suggestions).not.toContain("What's my average score?");
  });

  it("builds only on what the user has", () => {
    const nothing = suggestedQuestions({ plays: [], submissions: 0 }, []);

    expect(nothing.join(" ")).not.toMatch(/score|coach|Play/);
    expect(nothing.length).toBeGreaterThan(0);
  });

  it("asks about the user's own practice only when there is some", () => {
    const withPractice = suggestedQuestions(me, []).join(" ");
    const all = suggestedQuestions({ plays: [], submissions: 2 }, []).join(" ");

    expect(withPractice + all).toMatch(/score|coach/);
  });

  it("returns fewer, or none, when everything was asked", () => {
    let asked: string[] = [];
    for (let round = 0; round < 10; round += 1) {
      asked = [...asked, ...suggestedQuestions(me, asked)];
    }

    expect(suggestedQuestions(me, asked)).toEqual([]);
  });
});
