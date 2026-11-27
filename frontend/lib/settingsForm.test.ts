import { describe, expect, it } from "vitest";

import { toFormValues, toLiveSettings, validateSettings } from "./settingsForm";
import type { LiveSettings } from "./types";

const GOOD: LiveSettings = {
  search_boundary_text: "Out of scope.",
  proprietary_text: "Not found.",
  fallback_disclaimer: "General knowledge.",
  no_submissions_text: "No submissions.",
  mixed_note_text: "The rest is out of scope.",
  grounding_threshold: 0.35,
};

describe("validateSettings", () => {
  it("accepts valid values", () => {
    expect(validateSettings(toFormValues(GOOD))).toEqual({});
  });

  it("rejects an empty or blank text", () => {
    const errors = validateSettings({
      ...toFormValues(GOOD),
      proprietary_text: "   ",
    });

    expect(errors).toEqual({
      proprietary_text: "Proprietary Data text cannot be empty.",
    });
  });

  it("rejects a text that is too long", () => {
    const errors = validateSettings({
      ...toFormValues(GOOD),
      mixed_note_text: "x".repeat(501),
    });

    expect(errors.mixed_note_text).toMatch(/at most 500/);
  });

  it.each(["", "abc", "-0.1", "1.01", "NaN"])(
    "rejects the score limit %j",
    (value) => {
      const errors = validateSettings({
        ...toFormValues(GOOD),
        grounding_threshold: value,
      });

      expect(errors.grounding_threshold).toBeDefined();
    },
  );

  it.each(["0", "1", "0.35"])("accepts the score limit %j", (value) => {
    expect(
      validateSettings({ ...toFormValues(GOOD), grounding_threshold: value }),
    ).toEqual({});
  });
});

describe("toLiveSettings", () => {
  it("trims texts and turns the score limit into a number", () => {
    const form = {
      ...toFormValues(GOOD),
      search_boundary_text: "  Hi.  ",
      grounding_threshold: "0.5",
    };

    expect(toLiveSettings(form)).toEqual({
      ...GOOD,
      search_boundary_text: "Hi.",
      grounding_threshold: 0.5,
    });
  });
});
