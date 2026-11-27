import { describe, expect, it } from "vitest";

import { splitAnswer } from "./answerParts";

describe("splitAnswer", () => {
  it("returns plain text as one part", () => {
    expect(splitAnswer("No sources here.")).toEqual([
      { kind: "text", text: "No sources here." },
    ]);
  });

  it("splits out citation markers in order", () => {
    expect(splitAnswer("Rate is 94.2% [1]. Also [2][3]")).toEqual([
      { kind: "text", text: "Rate is 94.2% " },
      { kind: "citation", index: 1 },
      { kind: "text", text: ". Also " },
      { kind: "citation", index: 2 },
      { kind: "citation", index: 3 },
    ]);
  });

  it("leaves other brackets as text", () => {
    expect(splitAnswer("See [note] and [1a].")).toEqual([
      { kind: "text", text: "See [note] and [1a]." },
    ]);
  });

  it("keeps an unfinished marker at the end as text while streaming", () => {
    expect(splitAnswer("Rate [")).toEqual([{ kind: "text", text: "Rate [" }]);
  });

  it("handles empty text", () => {
    expect(splitAnswer("")).toEqual([]);
  });
});
