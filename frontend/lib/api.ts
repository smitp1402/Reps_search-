// Calls to the backend API. The browser talks to the API directly.
// The selected user travels in the X-User-Id header, never in the address or the body.

import type { FeedbackBody } from "./feedback";
import { readSseEvents } from "./sse";
import type { ApiEnvelope, Company, Me, StreamEvent, UserItem } from "./types";

// Fixed when the frontend is built (see NEXT_PUBLIC_API_URL in the build settings).
export const API_URL: string =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const USER_HEADER = "X-User-Id";
const UNREACHABLE_MESSAGE =
  "The search service cannot be reached. Please try again.";
const UNEXPECTED_MESSAGE = "Something went wrong. Please try again.";

/** An error whose message is safe to show to the user. */
export class ApiError extends Error {}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiEnvelope<unknown>;
    return typeof body.error === "string" && body.error
      ? body.error
      : UNEXPECTED_MESSAGE;
  } catch {
    return UNEXPECTED_MESSAGE;
  }
}

async function request(path: string, init: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch (error: unknown) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError(UNREACHABLE_MESSAGE);
  }
  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response));
  }
  return response;
}

async function getData<T>(
  path: string,
  userId?: string,
  signal?: AbortSignal,
): Promise<T> {
  const headers: Record<string, string> = userId
    ? { [USER_HEADER]: userId }
    : {};
  const response = await request(path, { headers, signal });
  const body = (await response.json()) as ApiEnvelope<T>;
  if (!body.success || body.data === null) {
    throw new ApiError(body.error ?? UNEXPECTED_MESSAGE);
  }
  return body.data;
}

// Choosing a company and a user, step 1: ask the backend for all companies.
export function getCompanies(signal?: AbortSignal): Promise<Company[]> {
  return getData<Company[]>("/api/companies", undefined, signal);
}

// Step 4: ask the backend for the people of one company.
export function getUsers(
  companyId: string,
  signal?: AbortSignal,
): Promise<UserItem[]> {
  return getData<UserItem[]>(
    `/api/companies/${encodeURIComponent(companyId)}/users`,
    undefined,
    signal,
  );
}

/** The chosen user's own profile. The user id travels in the X-User-Id header. */
export function getMe(userId: string, signal?: AbortSignal): Promise<Me> {
  return getData<Me>("/api/me", userId, signal);
}

/** Loads the file behind a citation. The caller must release the returned object URL. */
export async function getAssetUrl(
  assetId: string,
  userId: string,
  thumbnail = false,
  signal?: AbortSignal,
): Promise<string> {
  const query = thumbnail ? "?thumbnail=true" : "";
  const response = await request(
    `/api/assets/${encodeURIComponent(assetId)}/file${query}`,
    {
      headers: { [USER_HEADER]: userId },
      signal,
    },
  );
  return URL.createObjectURL(await response.blob());
}

/** Turns a recorded question into text on the server. The audio is not stored. */
export async function transcribeSpeech(
  audio: Blob,
  userId: string,
  signal?: AbortSignal,
): Promise<string> {
  const form = new FormData();
  form.append("audio", audio, "question");
  const response = await request("/api/transcribe", {
    method: "POST",
    headers: { [USER_HEADER]: userId },
    body: form,
    signal,
  });
  const body = (await response.json()) as ApiEnvelope<{ text: string }>;
  return body.data?.text ?? "";
}

/** Saves a vote and/or correction on an answer. Throws ApiError with a safe message. */
export async function sendFeedback(
  body: FeedbackBody,
  userId: string,
): Promise<void> {
  await request("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json", [USER_HEADER]: userId },
    body: JSON.stringify(body),
  });
}

/** Sends a question and yields the answer events. Abort the signal to stop the stream. */
export async function* streamSearch(
  query: string,
  userId: string,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const response = await request("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json", [USER_HEADER]: userId },
    body: JSON.stringify({ query }),
    signal,
  });
  if (!response.body) {
    throw new ApiError(UNEXPECTED_MESSAGE);
  }
  yield* readSseEvents(response.body);
}
