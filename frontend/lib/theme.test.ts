import { describe, expect, it } from "vitest";

import { parseThemeChoice, resolveTheme, THEME_INIT_SCRIPT } from "./theme";

describe("parseThemeChoice", () => {
  it("keeps the two fixed choices", () => {
    expect(parseThemeChoice("light")).toBe("light");
    expect(parseThemeChoice("dark")).toBe("dark");
  });

  it("treats anything else as system", () => {
    expect(parseThemeChoice(null)).toBe("system");
    expect(parseThemeChoice("")).toBe("system");
    expect(parseThemeChoice("purple")).toBe("system");
    expect(parseThemeChoice("system")).toBe("system");
  });
});

describe("resolveTheme", () => {
  it("follows the system only when system is chosen", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });
});

describe("THEME_INIT_SCRIPT", () => {
  function run(stored: string | null, systemDark: boolean): string {
    const dataset: Record<string, string> = {};
    new Function("localStorage", "matchMedia", "document", THEME_INIT_SCRIPT)(
      { getItem: () => stored },
      () => ({ matches: systemDark }),
      { documentElement: { dataset } },
    );
    return dataset.theme;
  }

  it("gives the same result as resolveTheme(parseThemeChoice())", () => {
    for (const stored of ["light", "dark", "system", null, "junk"]) {
      for (const systemDark of [true, false]) {
        expect(run(stored, systemDark)).toBe(
          resolveTheme(parseThemeChoice(stored), systemDark),
        );
      }
    }
  });

  it("falls back to light when storage is blocked", () => {
    const dataset: Record<string, string> = {};
    new Function("localStorage", "matchMedia", "document", THEME_INIT_SCRIPT)(
      {
        getItem: () => {
          throw new Error("blocked");
        },
      },
      () => ({ matches: true }),
      { documentElement: { dataset } },
    );
    expect(dataset.theme).toBe("light");
  });
});
