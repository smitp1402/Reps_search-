"use client";

import { useCallback, useSyncExternalStore } from "react";

// Whether the left menu is folded to a narrow strip. Kept in this browser (localStorage).
const SIDEBAR_STORAGE_KEY = "reps.sidebar";
const SIDEBAR_EVENT = "reps:sidebar";
const FOLDED = "folded";

function readFolded(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === FOLDED;
  } catch {
    // Storage can be blocked (private mode). The menu then simply starts open.
    return false;
  }
}

function saveFolded(folded: boolean): void {
  try {
    if (folded) {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, FOLDED);
    } else {
      window.localStorage.removeItem(SIDEBAR_STORAGE_KEY);
    }
  } catch {
    // Not saved: the choice still holds until the page is reloaded.
  }
  window.dispatchEvent(new Event(SIDEBAR_EVENT));
}

function subscribe(listener: () => void): () => void {
  window.addEventListener(SIDEBAR_EVENT, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(SIDEBAR_EVENT, listener);
    window.removeEventListener("storage", listener);
  };
}

export interface SidebarState {
  /** True when the menu is folded. Always false until the page runs in the browser. */
  folded: boolean;
  toggle: () => void;
}

/** The folded / open state of the left menu. The same on every page and after a reload. */
export function useSidebar(): SidebarState {
  const folded = useSyncExternalStore(subscribe, readFolded, () => false);
  const toggle = useCallback(() => saveFolded(!readFolded()), []);
  return { folded, toggle };
}
