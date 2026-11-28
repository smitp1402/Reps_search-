// Reads the answer stream (Server-Sent Events) sent by the API.

import type { StreamEvent } from "./types";

const EVENT_TYPES: ReadonlySet<string> = new Set([
  "token",
  "citation",
  "trace",
  "replace",
  "recommendations",
  "error",
  "done",
]);

const DATA_PREFIX = "data:";
const EVENT_SEPARATOR = "\n\n";

export interface ParsedSse {
  /** Complete events found in the text. */
  events: StreamEvent[];
  /** Text of an event that has not fully arrived yet. */
  rest: string;
}

function isStreamEvent(value: unknown): value is StreamEvent {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const type = (value as { type?: unknown }).type;
  return typeof type === "string" && EVENT_TYPES.has(type);
}

function parseBlock(block: string): StreamEvent[] {
  const data = block
    .split("\n")
    .filter((line) => line.startsWith(DATA_PREFIX))
    .map((line) => line.slice(DATA_PREFIX.length).trimStart())
    .join("\n");

  if (!data) {
    return [];
  }

  try {
    const value: unknown = JSON.parse(data);
    return isStreamEvent(value) ? [value] : [];
  } catch {
    // A broken event must not stop the rest of the answer.
    return [];
  }
}

/** Splits stream text into complete events and the unfinished remainder. */
export function parseSseBuffer(buffer: string): ParsedSse {
  const blocks = buffer.replace(/\r\n/g, "\n").split(EVENT_SEPARATOR);
  const rest = blocks[blocks.length - 1];
  const events = blocks.slice(0, -1).flatMap(parseBlock);
  return { events, rest };
}

/** Yields events as they arrive, even when one event is split across network chunks. */
export async function* readSseEvents(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<StreamEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let pending = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      const parsed = parseSseBuffer(
        pending + decoder.decode(value, { stream: true }),
      );
      pending = parsed.rest;
      yield* parsed.events;
    }
  } finally {
    reader.releaseLock();
  }
}
