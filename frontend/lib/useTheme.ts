"use client";

import { useSyncExternalStore } from "react";

import {
  readResolvedTheme,
  readThemeChoice,
  type ResolvedTheme,
  saveThemeChoice,
  subscribeTheme,
  type ThemeChoice,
} from "./theme";

export interface ThemeState {
  /** What the user picked. "system" until the page runs in the browser. */
  choice: ThemeChoice;
  /** What is on screen now. */
  resolved: ResolvedTheme;
  setChoice: (choice: ThemeChoice) => void;
}

/** The theme for React components. Re-renders when the choice or the system theme changes. */
export function useTheme(): ThemeState {
  const choice = useSyncExternalStore<ThemeChoice>(
    subscribeTheme,
    readThemeChoice,
    () => "system",
  );
  const resolved = useSyncExternalStore<ResolvedTheme>(
    subscribeTheme,
    readResolvedTheme,
    () => "light",
  );
  return { choice, resolved, setChoice: saveThemeChoice };
}
