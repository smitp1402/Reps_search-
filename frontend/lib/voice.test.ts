import { describe, expect, it } from "vitest";

import { DEFAULT_VOICE, parseVoiceSettings, speakableText } from "./voice";

describe("parseVoiceSettings", () => {
  it("returns the defaults for missing or broken storage", () => {
    expect(parseVoiceSettings(null)).toEqual(DEFAULT_VOICE);
    expect(parseVoiceSettings("not json")).toEqual(DEFAULT_VOICE);
    expect(parseVoiceSettings("42")).toEqual(DEFAULT_VOICE);
    expect(parseVoiceSettings("null")).toEqual(DEFAULT_VOICE);
  });

  it("reads valid settings", () => {
    const raw = JSON.stringify({
      enabled: false,
      voiceName: "Zira",
      rate: 1.3,
    });
    expect(parseVoiceSettings(raw)).toEqual({
      enabled: false,
      voiceName: "Zira",
      rate: 1.3,
    });
  });

  it("repairs each wrong field on its own", () => {
    const raw = JSON.stringify({ enabled: "yes", voiceName: 7, rate: "fast" });
    expect(parseVoiceSettings(raw)).toEqual(DEFAULT_VOICE);
  });

  it("keeps the speed inside the allowed range", () => {
    expect(parseVoiceSettings(JSON.stringify({ rate: 9 })).rate).toBe(2);
    expect(parseVoiceSettings(JSON.stringify({ rate: 0 })).rate).toBe(0.5);
    expect(parseVoiceSettings(JSON.stringify({ rate: 1.26 })).rate).toBe(1.3);
  });
});

describe("speakableText", () => {
  it("leaves out citation markers", () => {
    expect(speakableText("The rate is 94.2% [1], against 88.5% [2].")).toBe(
      "The rate is 94.2%, against 88.5%.",
    );
  });

  it("keeps other brackets and plain text", () => {
    expect(speakableText("Use [brackets] here.")).toBe("Use [brackets] here.");
    expect(speakableText("  Plain text.  ")).toBe("Plain text.");
  });

  it("gives an empty text for an answer of markers only", () => {
    expect(speakableText("[1] [2]")).toBe("");
  });
});
