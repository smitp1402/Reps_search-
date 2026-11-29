import { describe, expect, it } from "vitest";

import {
  MAX_RECORDING_MS,
  NO_SPEECH_MS,
  pickRecordingType,
  SILENCE_MS,
  SPEECH_LEVEL,
  startListening,
  track,
} from "./voiceInput";

const LOUD = SPEECH_LEVEL + 0.05;
const QUIET = SPEECH_LEVEL / 4;

describe("pickRecordingType", () => {
  it("prefers webm with opus", () => {
    expect(pickRecordingType(() => true)).toBe("audio/webm;codecs=opus");
  });

  it("falls back to what the browser can record", () => {
    expect(pickRecordingType((type) => type === "audio/mp4")).toBe("audio/mp4");
  });

  it("is empty when nothing is supported", () => {
    expect(pickRecordingType(() => false)).toBe("");
  });
});

describe("track", () => {
  it("keeps listening while the user speaks", () => {
    const state = track(startListening(0), LOUD, 500);

    expect(state.heardSpeech).toBe(true);
    expect(state.decision).toBe("listen");
  });

  it("stops after a pause that follows speech", () => {
    let state = track(startListening(0), LOUD, 500);
    state = track(state, QUIET, 600);
    expect(track(state, QUIET, 600 + SILENCE_MS - 1).decision).toBe("listen");

    expect(track(state, QUIET, 600 + SILENCE_MS).decision).toBe("done");
  });

  it("a short pause does not stop it", () => {
    let state = track(startListening(0), LOUD, 100);
    state = track(state, QUIET, 200);
    state = track(state, LOUD, 900);

    expect(track(state, QUIET, 200 + SILENCE_MS).decision).toBe("listen");
  });

  it("gives up when nobody speaks", () => {
    const state = track(startListening(0), QUIET, NO_SPEECH_MS);

    expect(state.decision).toBe("nothing");
  });

  it("stops a very long recording", () => {
    const state = track(startListening(0), LOUD, MAX_RECORDING_MS);

    expect(state.decision).toBe("done");
  });
});
