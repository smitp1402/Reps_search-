// Rules for recording a spoken question: which audio format to record, and when to
// stop. Kept apart from the browser APIs so they can be tested.

/** Formats the transcription model accepts, best first. */
const RECORDING_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4",
] as const;

/** Loudness (0 to 1) above which we count the sound as speech. */
export const SPEECH_LEVEL = 0.04;
/** A pause this long after speech ends the question. */
export const SILENCE_MS = 1500;
/** With no speech at all after this time, stop and send nothing. */
export const NO_SPEECH_MS = 8000;
/** A question never needs more than this. */
export const MAX_RECORDING_MS = 30000;

export function pickRecordingType(
  isSupported: (type: string) => boolean,
): string {
  return RECORDING_TYPES.find((type) => isSupported(type)) ?? "";
}

export type Decision = "listen" | "done" | "nothing";

export interface ListeningState {
  startedAt: number;
  heardSpeech: boolean;
  quietSince: number | null;
  decision: Decision;
}

export function startListening(now: number): ListeningState {
  return {
    startedAt: now,
    heardSpeech: false,
    quietSince: null,
    decision: "listen",
  };
}

/** The next state after one loudness reading. Returns a new object. */
export function track(
  state: ListeningState,
  level: number,
  now: number,
): ListeningState {
  const elapsed = now - state.startedAt;
  const speaking = level >= SPEECH_LEVEL;
  const heardSpeech = state.heardSpeech || speaking;
  const quietSince = speaking ? null : (state.quietSince ?? now);

  let decision: Decision = "listen";
  if (elapsed >= MAX_RECORDING_MS) {
    decision = heardSpeech ? "done" : "nothing";
  } else if (!heardSpeech && elapsed >= NO_SPEECH_MS) {
    decision = "nothing";
  } else if (
    heardSpeech &&
    quietSince !== null &&
    now - quietSince >= SILENCE_MS
  ) {
    decision = "done";
  }
  return { ...state, heardSpeech, quietSince, decision };
}
