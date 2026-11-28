import { describe, expect, it } from "vitest";

import { INITIAL_ANSWER } from "./answerState";
import { feedbackBody, MAX_CORRECTION_CHARS } from "./feedback";

const answer = {
  ...INITIAL_ANSWER,
  status: "done" as const,
  text: "The rate is 94.2% [1].",
  tier: "grounded" as const,
  citations: [
    {
      type: "citation" as const,
      index: 1,
      file_name: "guide.pdf",
      location: "Page 1",
      kind: "pdf",
      asset_id: "a1",
      has_file: true,
      has_thumbnail: false,
      label: "[guide.pdf: Page 1]",
    },
  ],
};

describe("feedbackBody", () => {
  it("sends the question, the answer and its citation labels with the vote", () => {
    expect(feedbackBody("What rate?", answer, "up", "")).toEqual({
      question: "What rate?",
      answer: "The rate is 94.2% [1].",
      tier: "grounded",
      citations: ["[guide.pdf: Page 1]"],
      vote: "up",
      correction: null,
    });
  });

  it("sends a trimmed correction, with or without a vote", () => {
    const body = feedbackBody("What rate?", answer, null, "  It is 95%.  ");

    expect(body.vote).toBeNull();
    expect(body.correction).toBe("It is 95%.");
  });

  it("keeps a correction within the limit", () => {
    const body = feedbackBody("q", answer, "down", "x".repeat(2000));

    expect(body.correction).toHaveLength(MAX_CORRECTION_CHARS);
  });
});
