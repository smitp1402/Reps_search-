import { describe, expect, it } from "vitest";

import {
  addQuestion,
  MAX_HISTORY,
  parseHistory,
  setPendingQuestion,
  takePendingQuestion,
} from "./history";

describe("addQuestion", () => {
  it("puts the newest question first and returns a new list", () => {
    const before = ["old"];
    const after = addQuestion(before, "  new  ");
    expect(after).toEqual(["new", "old"]);
    expect(before).toEqual(["old"]);
  });

  it("moves a repeated question to the top instead of listing it twice", () => {
    expect(addQuestion(["a", "What is PUE?", "b"], "what is pue?")).toEqual([
      "what is pue?",
      "a",
      "b",
    ]);
  });

  it("ignores an empty question", () => {
    expect(addQuestion(["a"], "   ")).toEqual(["a"]);
  });

  it("keeps at most the allowed number", () => {
    const many = Array.from({ length: MAX_HISTORY }, (_, n) => `q${n}`);
    const after = addQuestion(many, "newest");
    expect(after).toHaveLength(MAX_HISTORY);
    expect(after[0]).toBe("newest");
    expect(after).not.toContain(`q${MAX_HISTORY - 1}`);
  });
});

describe("parseHistory", () => {
  it("returns an empty list for missing or broken storage", () => {
    expect(parseHistory(null)).toEqual([]);
    expect(parseHistory("{oops")).toEqual([]);
    expect(parseHistory('{"a":1}')).toEqual([]);
  });

  it("drops entries that are not text", () => {
    expect(parseHistory('["a", 3, null, "", "b"]')).toEqual(["a", "b"]);
  });
});

describe("pending question", () => {
  it("is handed out once, to the right user only", () => {
    setPendingQuestion("user-1", "What Plays am I assigned?");
    expect(takePendingQuestion("user-1")).toBe("What Plays am I assigned?");
    expect(takePendingQuestion("user-1")).toBeNull();
  });

  it("is dropped when another user opens the chat page", () => {
    setPendingQuestion("user-1", "My score?");
    expect(takePendingQuestion("user-2")).toBeNull();
    expect(takePendingQuestion("user-1")).toBeNull();
  });
});
