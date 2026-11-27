"use client";

import { useMemo, useSyncExternalStore } from "react";

import {
  parseSelectedUser,
  readSelectedUserRaw,
  type SelectedUser,
  subscribeSelectedUser,
} from "./session";

export interface SelectedUserState {
  /** False while the page is still rendered on the server or just starting in the browser. */
  ready: boolean;
  user: SelectedUser | null;
}

const NOT_READY = "\u0000not-ready";

/** The selected user of this tab. Re-renders when it changes. */
export function useSelectedUser(): SelectedUserState {
  const raw = useSyncExternalStore(
    subscribeSelectedUser,
    readSelectedUserRaw,
    () => NOT_READY,
  );
  return useMemo(
    () =>
      raw === NOT_READY
        ? { ready: false, user: null }
        : { ready: true, user: parseSelectedUser(raw) },
    [raw],
  );
}
