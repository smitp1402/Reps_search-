// Calls to the backend API. The browser talks to the API directly.

import { readSseEvents } from "./sse";
import type { ApiEnvelope, StreamEvent } from "./types";

// Fixed when the frontend is built (see NEXT_PUBLIC_API_URL in the build settings).
export const API_URL: string = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const UNREACHABLE_MESSAGE = "The search service cannot be reached. Please try again.";
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

/** An error whose message is safe to show to the user. */
export class ApiError extends Error {}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiEnvelope<unknown>;
    return typeof body.error === "string" && body.error ? body.error : UNEXPECTED_MESSAGE;
  } catch {
    return UNEXPECTED_MESSAGE;
  }
}

/** Sends a question and yields the answer events. Abort the signal to stop the stream. */
export async function* streamSearch(
  query: string,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
      signal,
    });
  } catch (error: unknown) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError(UNREACHABLE_MESSAGE);
  }

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response));
  }
  if (!response.body) {
    throw new ApiError(UNEXPECTED_MESSAGE);
  }

  yield* readSseEvents(response.body);
}
