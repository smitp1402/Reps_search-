// Reading an answer aloud with the browser's built-in voice (the Web Speech API).
// Nothing is sent to a server. The settings are kept in this browser.

export interface VoiceSettings {
  enabled: boolean;
  /** Name of the chosen browser voice. Empty means the browser's default. */
  voiceName: string;
  /** Speaking speed. 1 is normal. */
  rate: number;
}

export const VOICE_STORAGE_KEY = "reps.voice";
export const MIN_RATE = 0.5;
export const MAX_RATE = 2;
export const RATE_STEP = 0.1;

export const DEFAULT_VOICE: VoiceSettings = {
  enabled: true,
  voiceName: "",
  rate: 1,
};

function clampRate(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return DEFAULT_VOICE.rate;
  }
  return Math.min(MAX_RATE, Math.max(MIN_RATE, Math.round(value * 10) / 10));
}

/** Reads stored settings. Anything unexpected falls back to the default, field by field. */
export function parseVoiceSettings(raw: string | null): VoiceSettings {
  if (!raw) {
    return DEFAULT_VOICE;
  }
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null) {
      return DEFAULT_VOICE;
    }
    const record = value as Record<string, unknown>;
    return {
      enabled:
        typeof record.enabled === "boolean"
          ? record.enabled
          : DEFAULT_VOICE.enabled,
      voiceName: typeof record.voiceName === "string" ? record.voiceName : "",
      rate: clampRate(record.rate),
    };
  } catch {
    return DEFAULT_VOICE;
  }
}

/**
 * The answer as it should be spoken: citation markers like [1] are left out,
 * because "one in square brackets" is noise to a listener.
 */
export function speakableText(answer: string): string {
  return answer
    .replace(/\s*\[\d+\]/g, "")
    .replace(/[ \t]+/g, " ")
    .replace(/ ([.,;:!?])/g, "$1")
    .trim();
}

// A tiny store, so the settings page and the chat page see the same values.
const listeners = new Set<() => void>();

export function subscribeVoice(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The raw stored text. A string, so React can compare snapshots cheaply. */
export function readVoiceRaw(): string | null {
  try {
    return window.localStorage.getItem(VOICE_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function saveVoiceSettings(settings: VoiceSettings): void {
  try {
    window.localStorage.setItem(
      VOICE_STORAGE_KEY,
      JSON.stringify({ ...settings, rate: clampRate(settings.rate) }),
    );
  } catch {
    // Storage can be blocked. The defaults are used then.
  }
  for (const listener of listeners) {
    listener();
  }
}
