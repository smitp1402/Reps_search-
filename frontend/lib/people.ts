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
