import { describe, expect, it } from "vitest";

import { filterPeople, firstName, initials } from "./people";
import type { UserItem } from "./types";

const PEOPLE: UserItem[] = [
  {
    id: "1",
    username: "daphne-kyberon",
    display_name: "Daphne Blake",
    role: "rep",
  },
  {
    id: "2",
    username: "harvey-kyberon",
    display_name: "Harvey Dent",
    role: "rep",
  },
];

describe("filterPeople", () => {
  it("returns everyone for an empty search", () => {
    expect(filterPeople(PEOPLE, "  ")).toEqual(PEOPLE);
  });

  it("matches the name or the username, ignoring case", () => {
    expect(filterPeople(PEOPLE, "DAPH").map((p) => p.id)).toEqual(["1"]);
    expect(filterPeople(PEOPLE, "dent").map((p) => p.id)).toEqual(["2"]);
    expect(filterPeople(PEOPLE, "kyberon").map((p) => p.id)).toEqual([
      "1",
      "2",
    ]);
  });

  it("returns nothing when nobody matches", () => {
    expect(filterPeople(PEOPLE, "zzz")).toEqual([]);
  });
});

describe("firstName", () => {
  it("takes the first word", () => {
    expect(firstName("Daphne Blake")).toBe("Daphne");
    expect(firstName("  Cher ")).toBe("Cher");
    expect(firstName("")).toBe("");
  });
});

describe("initials", () => {
  it("takes the first letter of the first and the last word", () => {
    expect(initials("Daphne Blake")).toBe("DB");
    expect(initials("Iris West-Allen")).toBe("IW");
    expect(initials("ana maria de souza")).toBe("AS");
  });

  it("handles one word and empty text", () => {
    expect(initials("Cher")).toBe("C");
    expect(initials("   ")).toBe("");
  });
});
