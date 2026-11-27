// The selected user, kept for this browser tab only.
// There is no login in this demo: selecting a user stands in for it.

export interface SelectedUser {
  id: string;
  displayName: string;
  companyId: string;
  companyName: string;
}

const STORAGE_KEY = "reps.selectedUser";

function isSelectedUser(value: unknown): value is SelectedUser {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const record = value as Record<string, unknown>;
  return ["id", "displayName", "companyId", "companyName"].every(
    (key) => typeof record[key] === "string" && record[key] !== "",
  );
}

/** Reads the stored user. Anything unexpected in storage counts as "no user". */
export function parseSelectedUser(raw: string | null): SelectedUser | null {
  if (!raw) {
    return null;
  }
  try {
    const value: unknown = JSON.parse(raw);
    return isSelectedUser(value) ? value : null;
  } catch {
    return null;
  }
}

// A tiny store, so React components re-render when the selected user changes.
const listeners = new Set<() => void>();

function notify(): void {
  for (const listener of listeners) {
    listener();
  }
}

export function subscribeSelectedUser(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The raw stored text. A string, so React can compare snapshots cheaply. */
export function readSelectedUserRaw(): string | null {
  return window.sessionStorage.getItem(STORAGE_KEY);
}

export function saveSelectedUser(user: SelectedUser): void {
  window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(user));
  notify();
}

export function clearSelectedUser(): void {
  window.sessionStorage.removeItem(STORAGE_KEY);
  notify();
}
