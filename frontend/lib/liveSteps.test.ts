import { describe, expect, it } from "vitest";

import { nextActivity } from "./liveSteps";
import type { TraceEvent } from "./types";

function step(name: string): TraceEvent {
  return { type: "trace", step: name, detail: `${name} done` };
}

describe("nextActivity", () => {
  it("starts by reading the question", () => {
    expect(nextActivity([])).toBe("Reading your question…");
  });

  it("follows the pipeline step by step", () => {
    expect(nextActivity([step("classify")])).toBe("Checking what you may see…");
    expect(nextActivity([step("classify"), step("access")])).toBe(
      "Searching your materials…",
    );
    expect(nextActivity([step("access"), step("search")])).toBe(
      "Writing the answer…",
    );
    expect(nextActivity([step("search"), step("names")])).toBe(
      "Writing the answer…",
    );
  });

  it("reads records for scores and Plays", () => {
    expect(nextActivity([step("scores")])).toBe("Reading your records…");
    expect(nextActivity([step("plays")])).toBe("Reading your records…");
  });

  it("finishes for any other step", () => {
    expect(nextActivity([step("route")])).toBe("Finishing…");
  });
});
