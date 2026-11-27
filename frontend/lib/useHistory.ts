"use client";

import { useCallback, useMemo, useSyncExternalStore } from "react";

import { parseHistory, readHistoryRaw, subscribeHistory } from "./history";

/** This user's questions in this tab, newest first. Empty when nobody is selected. */
export function useHistory(userId: string | null): string[] {
  const read = useCallback(
    () => (userId ? readHistoryRaw(userId) : null),
    [userId],
  );
  const raw = useSyncExternalStore(subscribeHistory, read, () => null);
  return useMemo(() => parseHistory(raw), [raw]);
}
