import { describe, expect, it } from "vitest";

import {
  type ChatSession,
  MAX_SESSIONS,
  parseSessions,
  sessionFrom,
  upsertSession,
} from "./sessions";
import { addTurn, type Turn, updateTurn } from "./thread";

function answered(question: string, text: string): Turn[] {
  const turns = addTurn([], question);
  const withText = updateTurn(turns, turns[0].id, {
    kind: "event",
    event: { type: "token", text },
  });
  return updateTurn(withText, turns[0].id, {
    kind: "event",
    event: { type: "done", outcome: "answered", tier: "grounded" },
  });
}

describe("sessionFrom", () => {
  it("is named after its first question", () => {
    const turns = addTurn(answered("What is PUE?", "1.14"), "And my score?");

    expect(sessionFrom("s1", 100, turns).title).toBe("What is PUE?");
  });

  it("stores a turn that was still loading as stopped", () => {
    const session = sessionFrom("s1", 100, addTurn([], "Still loading"));

    expect(session.turns[0].answer.status).toBe("stopped");
  });
});

describe("upsertSession", () => {
  const first = sessionFrom("a", 1, answered("one", "1"));
  const second = sessionFrom("b", 2, answered("two", "2"));

  it("puts a new session on top", () => {
    expect(upsertSession([first], second).map((item) => item.id)).toEqual([
      "b",
      "a",
    ]);
  });

  it("replaces a session with the same id, in its place", () => {
    const longer = sessionFrom("a", 1, addTurn(first.turns, "more"));
    const result = upsertSession([second, first], longer);

    expect(result.map((item) => item.id)).toEqual(["b", "a"]);
    expect(result[1].turns).toHaveLength(2);
  });

  it("does not change the list it was given", () => {
    const list = [first];
    upsertSession(list, second);

    expect(list).toEqual([first]);
  });

  it("keeps at most the allowed number, dropping the oldest", () => {
    let list: ChatSession[] = [];
    for (let n = 0; n < MAX_SESSIONS + 2; n += 1) {
      list = upsertSession(
        list,
        sessionFrom(`s${n}`, n, answered(`q${n}`, "x")),
      );
    }

    expect(list).toHaveLength(MAX_SESSIONS);
    expect(list[0].id).toBe(`s${MAX_SESSIONS + 1}`);
    expect(list.map((item) => item.id)).not.toContain("s0");
  });
});

describe("parseSessions", () => {
  it("reads back what was stored", () => {
    const stored = [sessionFrom("a", 1, answered("one", "The answer [1]"))];

    expect(parseSessions(JSON.stringify(stored))).toEqual(stored);
  });

  it("returns an empty list for missing or broken storage", () => {
    expect(parseSessions(null)).toEqual([]);
    expect(parseSessions("{oops")).toEqual([]);
    expect(parseSessions('{"a":1}')).toEqual([]);
  });

  it("drops sessions and turns that do not have the expected shape", () => {
    const good = sessionFrom("a", 1, answered("one", "1"));
    const raw = JSON.stringify([
      good,
      { id: 5, title: "wrong id", startedAt: 1, turns: [] },
      { id: "empty", title: "no turns", startedAt: 1, turns: [] },
      {
        id: "b",
        title: "broken turn",
        startedAt: 2,
        turns: [{ id: 1, question: "q", answer: { status: "exploded" } }],
      },
      "text",
      null,
    ]);

    expect(parseSessions(raw)).toEqual([good]);
  });

  it("never brings back a loading state", () => {
    const loading = {
      id: "a",
      title: "one",
      startedAt: 1,
      turns: addTurn([], "one"),
    };

    const [session] = parseSessions(JSON.stringify([loading]));

    expect(session.turns[0].answer.status).toBe("stopped");
  });
});

describe("saved recommendations", () => {
  const rep = {
    rep_id: "rep-1",
    title: "Handle the price question",
    play_title: "Launch Play",
    rep_type: "watch",
    reason: "Related to your question",
    task: "Watch the video.",
    asset_id: "ast-1",
    has_file: true,
    has_thumbnail: false,
  };

  function stored(recommendations: unknown): string {
    const session = sessionFrom("s1", 1, answered("one", "1"));
    const [turn] = session.turns;
    const answer = { ...turn.answer, recommendations };
    return JSON.stringify([{ ...session, turns: [{ ...turn, answer }] }]);
  }

  it("come back with the session", () => {
    const [session] = parseSessions(stored([rep]));

    expect(session.turns[0].answer.recommendations).toEqual([rep]);
  });

  it("are empty for a session saved before they existed", () => {
    const [session] = parseSessions(stored(undefined));

    expect(session.turns[0].answer.recommendations).toEqual([]);
  });

  it("drop a session whose saved cards do not have the expected shape", () => {
    expect(parseSessions(stored([{ ...rep, title: 7 }]))).toEqual([]);
    expect(parseSessions(stored([{ ...rep, rep_type: "other" }]))).toEqual([]);
    expect(parseSessions(stored("none"))).toEqual([]);
  });
});

describe("saved citations", () => {
  const citation = {
    type: "citation",
    index: 1,
    file_name: "guide.pdf",
    location: "Page 2",
    kind: "pdf",
    asset_id: "a1",
    has_file: true,
    has_thumbnail: false,
    label: "[guide.pdf: Page 2]",
  };

  function stored(saved: object): string {
    const session = sessionFrom("s1", 1, answered("one", "1"));
    const [turn] = session.turns;
    const answer = { ...turn.answer, citations: [saved] };
    return JSON.stringify([{ ...session, turns: [{ ...turn, answer }] }]);
  }

  it("come back with their page and exact text", () => {
    const full = { ...citation, page: 2, excerpt: "Onset | 60 minutes" };

    const [session] = parseSessions(stored(full));

    expect(session.turns[0].answer.citations).toEqual([full]);
  });

  it("saved before page and text existed still load", () => {
    expect(parseSessions(stored(citation))).toHaveLength(1);
  });

  it("with a wrong page or text drop the session", () => {
    expect(parseSessions(stored({ ...citation, page: "2" }))).toEqual([]);
    expect(parseSessions(stored({ ...citation, excerpt: 5 }))).toEqual([]);
  });
});
