import { describe, expect, it } from "vitest";

import { parseSelectedUser } from "./session";

const USER = {
  id: "u1",
  displayName: "Daphne Blake",
  companyId: "c1",
  companyName: "Kyberon",
};

describe("parseSelectedUser", () => {
  it("reads a stored user", () => {
    expect(parseSelectedUser(JSON.stringify(USER))).toEqual(USER);
  });

  it("returns null when nothing is stored", () => {
    expect(parseSelectedUser(null)).toBeNull();
    expect(parseSelectedUser("")).toBeNull();
  });

  it("returns null for broken or incomplete data", () => {
    expect(parseSelectedUser("{not json")).toBeNull();
    expect(parseSelectedUser(JSON.stringify({ id: "u1" }))).toBeNull();
    expect(parseSelectedUser(JSON.stringify({ ...USER, id: "" }))).toBeNull();
    expect(parseSelectedUser(JSON.stringify([USER]))).toBeNull();
  });
});
