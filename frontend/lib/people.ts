// Finding a person in the list on the onboarding page.

import type { UserItem } from "./types";

/** People whose name or username contains the typed text. Case does not matter. */
export function filterPeople(
  people: readonly UserItem[],
  typed: string,
): UserItem[] {
  const wanted = typed.trim().toLowerCase();
  if (!wanted) {
    return [...people];
  }
  return people.filter(
    (person) =>
      person.display_name.toLowerCase().includes(wanted) ||
      person.username.toLowerCase().includes(wanted),
  );
}

/** "Daphne Blake" -> "Daphne". Used for the greeting. */
export function firstName(displayName: string): string {
  return displayName.trim().split(/\s+/)[0] ?? "";
}

/** "Daphne Blake" -> "DB", "Cher" -> "C". At most two letters, for the profile picture. */
export function initials(displayName: string): string {
  const words = displayName.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) {
    return "";
  }
  const first = words[0][0];
  const last = words.length > 1 ? words[words.length - 1][0] : "";
  return (first + last).toUpperCase();
}
