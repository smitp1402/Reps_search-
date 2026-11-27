"use client";

import { useEffect, useState } from "react";

import { ApiError, isAbortError } from "./api";

export type Loadable<T> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "error"; message: string };

export interface Load<T> {
  state: Loadable<T>;
  retry: () => void;
}

const LOAD_FAILED = "This could not be loaded. Please try again.";

/**
 * Loads data when `key` changes. A null key means "nothing to load yet".
 * `load` must depend only on `key`; it is not watched itself.
 */
export function useLoad<T>(
  key: string | null,
  load: (signal: AbortSignal) => Promise<T>,
): Load<T> {
  const [result, setResult] = useState<{
    key: string;
    state: Loadable<T>;
  } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const requestKey = key === null ? null : `${key}#${attempt}`;

  useEffect(() => {
    if (requestKey === null) {
      return;
    }
    const controller = new AbortController();
    load(controller.signal)
      .then((data) =>
        setResult({ key: requestKey, state: { status: "ready", data } }),
      )
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          const message =
            error instanceof ApiError ? error.message : LOAD_FAILED;
          setResult({ key: requestKey, state: { status: "error", message } });
        }
      });
    return () => controller.abort();
    // `load` is a new function on every render; the key says when to load again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  return {
    // A result for an older key is never shown: the state is "loading" until the new one arrives.
    state:
      result && result.key === requestKey
        ? result.state
        : { status: "loading" },
    retry: () => setAttempt((count) => count + 1),
  };
}
