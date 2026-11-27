"use client";

import { Square, Volume2 } from "lucide-react";

import { CARD, FIELD, FOCUS_RING, OUTLINE_BUTTON } from "@/lib/ui";
import {
  useBrowserVoices,
  useSpeech,
  useSpeechSupported,
  useVoiceSettings,
} from "@/lib/useVoice";
import { MAX_RATE, MIN_RATE, RATE_STEP, saveVoiceSettings } from "@/lib/voice";

const SAMPLE = "This is how an answer sounds when it is read aloud.";

/** Reading answers aloud with the browser's own voice. Kept in this browser. */
export function VoiceCard() {
  const supported = useSpeechSupported();
  const settings = useVoiceSettings();
  const voices = useBrowserVoices();
  const speech = useSpeech(settings);

  return (
    <section
      aria-labelledby="voice-title"
      className={`${CARD} flex flex-col gap-4 p-6`}
    >
      <h2 id="voice-title" className="text-lg font-semibold">
        Voice
      </h2>

      {!supported ? (
        <p className="text-sm text-muted">
          This browser has no built-in voice, so answers cannot be read aloud
          here.
        </p>
      ) : (
        <>
          <label className="flex cursor-pointer items-center justify-between gap-3 text-sm">
            Read answers aloud
            <input
              type="checkbox"
              role="switch"
              checked={settings.enabled}
              onChange={(event) => {
                speech.stop();
                saveVoiceSettings({
                  ...settings,
                  enabled: event.target.checked,
                });
              }}
              className={`relative h-6 w-11 shrink-0 cursor-pointer appearance-none rounded-full bg-border transition-colors duration-200 before:absolute before:left-0.5 before:top-0.5 before:size-5 before:rounded-full before:bg-white before:transition-transform checked:before:bg-primary-foreground before:duration-200 checked:bg-primary checked:before:translate-x-5 ${FOCUS_RING}`}
            />
          </label>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="voice-name" className="text-sm font-medium">
              Voice
            </label>
            <select
              id="voice-name"
              value={
                voices.some((voice) => voice.name === settings.voiceName)
                  ? settings.voiceName
                  : ""
              }
              disabled={!settings.enabled}
              onChange={(event) =>
                saveVoiceSettings({
                  ...settings,
                  voiceName: event.target.value,
                })
              }
              className={`${FIELD} h-11 py-0`}
            >
              <option value="">Browser default</option>
              {voices.map((voice) => (
                <option key={voice.name} value={voice.name}>
                  {voice.name} ({voice.lang})
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-3 text-sm">
            <label htmlFor="voice-rate" className="font-medium">
              Speed
            </label>
            <input
              id="voice-rate"
              type="range"
              min={MIN_RATE}
              max={MAX_RATE}
              step={RATE_STEP}
              value={settings.rate}
              disabled={!settings.enabled}
              onChange={(event) =>
                saveVoiceSettings({
                  ...settings,
                  rate: Number(event.target.value),
                })
              }
              className={`h-2 min-w-0 flex-1 cursor-pointer rounded-full accent-primary disabled:cursor-not-allowed disabled:opacity-40 ${FOCUS_RING}`}
            />
            <span className="w-10 text-right tabular-nums text-muted">
              {settings.rate.toFixed(1)}×
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={!settings.enabled}
              onClick={() =>
                speech.speaking ? speech.stop() : speech.speak(SAMPLE)
              }
              className={`${OUTLINE_BUTTON} h-10 px-4 text-sm`}
            >
              {speech.speaking ? (
                <Square className="size-3.5" aria-hidden="true" />
              ) : (
                <Volume2 className="size-4" aria-hidden="true" />
              )}
              {speech.speaking ? "Stop" : "Test the voice"}
            </button>
            {speech.failed && (
              <span role="alert" className="text-sm text-danger">
                The browser could not play the voice.
              </span>
            )}
          </div>
        </>
      )}
    </section>
  );
}
