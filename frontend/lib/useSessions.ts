"use client";

import { useCallback, useMemo, useSyncExternalStore } from "react";

import {
  type ChatSession,
  parseSessions,
  readSessionsRaw,
  subscribeSessions,
} from "./sessions";

/** This user's saved sessions in this tab, newest first. Empty when nobody is selected. */
export function useSessions(userId: string | null): ChatSession[] {
  const read = useCallback(
    () => (userId ? readSessionsRaw(userId) : null),
    [userId],
  );
  const raw = useSyncExternalStore(subscribeSessions, read, () => null);
  return useMemo(() => parseSessions(raw), [raw]);
}
