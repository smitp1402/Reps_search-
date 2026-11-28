import { describe, expect, it } from "vitest";

import { parseSseBuffer, readSseEvents } from "./sse";

function sse(type: string, data: object): string {
  return `event: ${type}\ndata: ${JSON.stringify(data)}\n\n`;
}

function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)));
      controller.close();
    },
  });
}

describe("parseSseBuffer", () => {
  it("reads one complete event", () => {
    const result = parseSseBuffer(
      sse("token", { type: "token", text: "Hello " }),
    );

    expect(result.events).toEqual([{ type: "token", text: "Hello " }]);
    expect(result.rest).toBe("");
  });

  it("reads several events from one piece of text", () => {
    const text =
      sse("token", { type: "token", text: "a" }) +
      sse("done", { type: "done", outcome: "answered" });

    expect(parseSseBuffer(text).events).toHaveLength(2);
  });

  it("keeps an unfinished event as rest", () => {
    const full = sse("token", { type: "token", text: "Hello" });
    const firstHalf = full.slice(0, 20);

    const result = parseSseBuffer(firstHalf);

    expect(result.events).toEqual([]);
    expect(result.rest).toBe(firstHalf);
  });

  it("accepts Windows line endings", () => {
    const text = 'event: token\r\ndata: {"type":"token","text":"x"}\r\n\r\n';

    expect(parseSseBuffer(text).events).toEqual([{ type: "token", text: "x" }]);
  });

  it("skips data that is not valid JSON", () => {
    const text =
      "event: token\ndata: {not json\n\n" +
      sse("token", { type: "token", text: "ok" });

    expect(parseSseBuffer(text).events).toEqual([
      { type: "token", text: "ok" },
    ]);
  });

  it("skips events with an unknown type", () => {
    const text = sse("surprise", { type: "surprise", text: "?" });

    expect(parseSseBuffer(text).events).toEqual([]);
  });

  it("keeps newlines that are inside the text", () => {
    const text = sse("token", { type: "token", text: "one\ntwo" });

    expect(parseSseBuffer(text).events).toEqual([
      { type: "token", text: "one\ntwo" },
    ]);
  });
});

describe("readSseEvents", () => {
  it("joins events that arrive split across chunks", async () => {
    const full =
      sse("token", { type: "token", text: "Hello " }) +
      sse("token", { type: "token", text: "world" }) +
      sse("done", { type: "done", outcome: "answered" });
    const chunks = [full.slice(0, 15), full.slice(15, 70), full.slice(70)];

    const events = [];
    for await (const event of readSseEvents(streamOf(chunks))) {
      events.push(event);
    }

    expect(events).toEqual([
      { type: "token", text: "Hello " },
      { type: "token", text: "world" },
      { type: "done", outcome: "answered" },
    ]);
  });

  it("handles characters that are split across chunks", async () => {
    const bytes = new TextEncoder().encode(
      sse("token", { type: "token", text: "21.8°C" }),
    );
    const cut = bytes.findIndex((byte) => byte === 0xc2) + 1; // inside the "°" character
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, cut));
        controller.enqueue(bytes.slice(cut));
        controller.close();
      },
    });

    const events = [];
    for await (const event of readSseEvents(stream)) {
      events.push(event);
    }

    expect(events).toEqual([{ type: "token", text: "21.8°C" }]);
  });
});

describe("the recommendations event", () => {
  it("is read like the other events", () => {
    const { events } = parseSseBuffer(
      'event: recommendations\ndata: {"type":"recommendations","items":[]}\n\n',
    );

    expect(events).toEqual([{ type: "recommendations", items: [] }]);
  });
});
