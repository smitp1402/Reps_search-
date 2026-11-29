import { describe, expect, it } from "vitest";

import { answerReducer, INITIAL_ANSWER, type AnswerState } from "./answerState";
import type { Recommendation, StreamEvent } from "./types";

function run(
  events: StreamEvent[],
  from: AnswerState = INITIAL_ANSWER,
): AnswerState {
  const started = answerReducer(from, { kind: "start" });
  return events.reduce(
    (state, event) => answerReducer(state, { kind: "event", event }),
    started,
  );
}

describe("answerReducer", () => {
  it("waits after start, with everything empty", () => {
    const state = answerReducer(INITIAL_ANSWER, { kind: "start" });

    expect(state).toEqual({ ...INITIAL_ANSWER, status: "waiting" });
  });

  it("adds tokens to the text in order", () => {
    const state = run([
      { type: "token", text: "Hello " },
      { type: "token", text: "world" },
    ]);

    expect(state.status).toBe("streaming");
    expect(state.text).toBe("Hello world");
  });

  it("collects citations and trace steps", () => {
    const state = run([
      { type: "trace", step: "mode", detail: "fake" },
      {
        type: "citation",
        index: 1,
        file_name: "a.pdf",
        location: "Page 1",
        kind: "pdf_page",
        asset_id: null,
        has_file: false,
        has_thumbnail: false,
        label: "[a.pdf: Page 1]",
      },
    ]);

    expect(state.trace).toHaveLength(1);
    expect(state.citations[0].file_name).toBe("a.pdf");
  });

  it("is done after the done event", () => {
    const state = run([
      { type: "token", text: "x" },
      { type: "done", outcome: "answered", tier: "grounded" },
    ]);

    expect(state.status).toBe("done");
  });

  it("keeps the error when done follows an error", () => {
    const state = run([
      { type: "token", text: "partial" },
      { type: "error", message: "The answer was interrupted." },
      { type: "done", outcome: "error", tier: null },
    ]);

    expect(state.status).toBe("error");
    expect(state.error).toBe("The answer was interrupted.");
    expect(state.text).toBe("partial");
  });

  it("clears the previous answer when a new one starts", () => {
    const previous = run([
      { type: "token", text: "old answer" },
      { type: "done", outcome: "answered", tier: "grounded" },
    ]);

    const next = answerReducer(previous, { kind: "start" });

    expect(next.text).toBe("");
    expect(next.citations).toEqual([]);
  });

  it("returns to the initial state on reset", () => {
    const state = answerReducer(run([{ type: "token", text: "x" }]), {
      kind: "reset",
    });

    expect(state).toEqual(INITIAL_ANSWER);
  });

  it("does not change the previous state object", () => {
    const before = answerReducer(INITIAL_ANSWER, { kind: "start" });
    const snapshot = structuredClone(before);

    answerReducer(before, {
      kind: "event",
      event: { type: "token", text: "x" },
    });

    expect(before).toEqual(snapshot);
  });

  it("stop marks a running answer as stopped, not as done", () => {
    const running = run([{ type: "token", text: "x" }]);
    const failed = answerReducer(running, { kind: "fail", message: "no" });

    const stopped = answerReducer(running, { kind: "stop" });
    expect(stopped.status).toBe("stopped");
    expect(stopped.text).toBe("x");
    expect(stopped.tier).toBeNull();
    expect(answerReducer(failed, { kind: "stop" }).status).toBe("error");
  });

  it("stop after done leaves the checked answer done", () => {
    const finished = run([
      { type: "token", text: "x" },
      { type: "done", outcome: "answered", tier: "grounded" },
    ]);

    expect(answerReducer(finished, { kind: "stop" })).toBe(finished);
  });

  it("remembers which path produced the answer", () => {
    const state = run([
      { type: "token", text: "x" },
      { type: "done", outcome: "refused", tier: "search_boundary" },
    ]);

    expect(state.tier).toBe("search_boundary");
  });

  it("replace swaps the text and drops the sources", () => {
    const state = run([
      { type: "token", text: "The rate is 99%." },
      {
        type: "citation",
        index: 1,
        file_name: "a.pdf",
        location: "Page 1",
        kind: "pdf",
        asset_id: null,
        has_file: false,
        has_thumbnail: false,
        label: "[a.pdf: Page 1]",
      },
      { type: "replace", text: "" },
      { type: "token", text: "I cannot find this." },
    ]);

    expect(state.text).toBe("I cannot find this.");
    expect(state.citations).toEqual([]);
  });
});

const REP: Recommendation = {
  rep_id: "rep-1",
  title: "Handle the price question",
  play_title: "Launch Play",
  rep_type: "practice",
  reason: "Not practised yet",
  task: "Record a one-minute answer.",
  asset_id: null,
  has_file: false,
  has_thumbnail: false,
};

describe("recommendations", () => {
  it("are kept from their event", () => {
    const state = run([
      { type: "token", text: "Answer" },
      { type: "recommendations", items: [REP] },
      { type: "done", outcome: "answered", tier: "grounded" },
    ]);

    expect(state.recommendations).toEqual([REP]);
  });

  it("are cleared when a new answer starts", () => {
    const before = run([{ type: "recommendations", items: [REP] }]);

    expect(
      answerReducer(before, { kind: "start" }).recommendations,
    ).toEqual([]);
  });
});
