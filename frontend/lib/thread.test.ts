import { afterEach, describe, expect, it } from "vitest";

import {
  addTurn,
  clearThread,
  keepThread,
  MAX_TURNS,
  restoreThread,
  settle,
  type Turn,
  updateTurn,
} from "./thread";

afterEach(clearThread);

describe("addTurn", () => {
  it("adds a loading turn at the end and keeps earlier turns", () => {
    const first = addTurn([], "one");
    const second = addTurn(first, "two");
    expect(second.map((turn) => turn.question)).toEqual(["one", "two"]);
    expect(second[1].answer.status).toBe("waiting");
    expect(second[1].id).not.toBe(second[0].id);
    expect(first).toHaveLength(1);
  });

  it("stops an earlier turn that was still loading", () => {
    const turns = addTurn(addTurn([], "one"), "two");
    expect(turns[0].answer.status).toBe("done");
  });

  it("drops the oldest turns past the limit", () => {
    let turns: Turn[] = [];
    for (let n = 0; n < MAX_TURNS + 3; n += 1) {
      turns = addTurn(turns, `q${n}`);
    }
    expect(turns).toHaveLength(MAX_TURNS);
    expect(turns[0].question).toBe("q3");
  });
});

describe("updateTurn", () => {
  it("changes only the turn with the given id", () => {
    const turns = addTurn(addTurn([], "one"), "two");
    const next = updateTurn(turns, turns[1].id, {
      kind: "event",
      event: { type: "token", text: "Hi" },
    });
    expect(next[1].answer.text).toBe("Hi");
    expect(next[0]).toBe(turns[0]);
  });

  it("ignores an id that is gone", () => {
    const turns = addTurn([], "one");
    expect(updateTurn(turns, 99, { kind: "stop" })).toEqual(turns);
  });
});

describe("settle", () => {
  it("leaves finished turns alone", () => {
    const done = updateTurn(addTurn([], "one"), 1, { kind: "stop" });
    expect(settle(done)).toEqual(done);
  });
});

describe("kept thread", () => {
  it("comes back for the same user, with loading turns stopped", () => {
    keepThread("user-1", addTurn([], "one"));
    const back = restoreThread("user-1");
    expect(back).toHaveLength(1);
    expect(back[0].answer.status).toBe("done");
  });

  it("is never given to another user, and is thrown away then", () => {
    keepThread("user-1", addTurn([], "one"));
    expect(restoreThread("user-2")).toEqual([]);
    expect(restoreThread("user-1")).toEqual([]);
  });
});
