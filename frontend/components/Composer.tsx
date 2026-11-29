"use client";

import { ArrowUp, LoaderCircle, Mic, Square } from "lucide-react";
import type { FormEvent, RefObject } from "react";

import { FOCUS_RING } from "@/lib/ui";
import type { VoiceInput } from "@/lib/useVoiceInput";

import { OrbWave } from "./Orb";

interface ComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  busy: boolean;
  error: string | null;
  /** The line under the field that says what is searched. */
  hint: string | null;
  maxLength: number;
  inputRef: RefObject<HTMLInputElement | null>;
  /** Speaking a question. Missing: no microphone button. */
  voice?: VoiceInput;
}

const ROUND_BUTTON = `inline-flex size-11 shrink-0 items-center justify-center rounded-full transition duration-150 ${FOCUS_RING}`;

/** The question field at the bottom of the chat page. */
export function Composer({
  value,
  onChange,
  onSubmit,
  onStop,
  busy,
  error,
  hint,
  maxLength,
  inputRef,
  voice,
}: ComposerProps) {
  const listening = voice?.status === "listening";
  const transcribing = voice?.status === "transcribing";
  const shownError = error ?? voice?.error ?? null;
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!busy) {
      onSubmit();
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-2">
      <div
        className={`flex items-center gap-2 rounded-2xl border bg-surface py-1.5 pl-5 pr-1.5 shadow-card transition-colors duration-150 focus-within:border-primary ${
          shownError
            ? "border-danger"
            : listening
              ? "border-primary"
              : "border-border"
        }`}
      >
        {listening || transcribing ? (
          <div
            role="status"
            aria-live="polite"
            className="flex h-11 min-w-0 flex-1 items-center gap-3"
          >
            <span
              className="inline-flex origin-center transition-transform duration-100"
              style={{
                transform: `scaleY(${0.6 + (voice?.level ?? 0) * 1.4})`,
              }}
            >
              <OrbWave
                className="h-10 w-24"
                state={listening ? "speaking" : "thinking"}
              />
            </span>
            <span className="truncate text-sm text-muted">
              {listening
                ? "Listening… stop talking to send"
                : "Turning your speech into text…"}
            </span>
          </div>
        ) : (
          <input
            ref={inputRef}
            id="query"
            name="query"
            type="text"
            autoComplete="off"
            value={value}
            maxLength={maxLength}
            onChange={(event) => onChange(event.target.value)}
            placeholder="Ask about your training or your practice…"
            aria-label="Your question"
            aria-invalid={error !== null}
            aria-describedby={
              error ? "query-error" : hint ? "query-hint" : undefined
            }
            className="h-11 min-w-0 flex-1 bg-transparent text-base outline-none placeholder:text-muted"
          />
        )}
        {voice?.supported && !busy && (
          <button
            type="button"
            onClick={listening ? voice.finish : voice.start}
            disabled={transcribing}
            aria-label={listening ? "Stop and send" : "Speak your question"}
            aria-pressed={listening}
            title={listening ? "Stop and send" : "Speak your question"}
            className={`${ROUND_BUTTON} disabled:cursor-not-allowed disabled:opacity-40 ${
              listening
                ? "bg-danger text-white hover:opacity-90"
                : "border border-border text-muted hover:border-primary hover:text-primary"
            }`}
          >
            {transcribing ? (
              <LoaderCircle
                className="size-5 animate-spin"
                aria-hidden="true"
              />
            ) : listening ? (
              <Square className="size-4" aria-hidden="true" />
            ) : (
              <Mic className="size-5" aria-hidden="true" />
            )}
          </button>
        )}
        {/* Separate keys: React must not turn the Stop button into the submit
            button during the same click, or the browser also submits the form. */}
        {busy ? (
          <button
            key="stop"
            type="button"
            onClick={onStop}
            aria-label="Stop the answer"
            className={`${ROUND_BUTTON} border border-border hover:border-danger hover:text-danger active:opacity-80`}
          >
            <Square className="size-4" aria-hidden="true" />
          </button>
        ) : (
          <button
            key="ask"
            type="submit"
            aria-label="Ask"
            disabled={listening || transcribing}
            className={`${ROUND_BUTTON} disabled:cursor-not-allowed disabled:opacity-40 bg-primary text-primary-foreground hover:opacity-90 active:opacity-80`}
          >
            <ArrowUp className="size-5" aria-hidden="true" />
          </button>
        )}
      </div>
      {shownError ? (
        <p id="query-error" role="alert" className="px-1 text-sm text-danger">
          {shownError}
        </p>
      ) : (
        hint && (
          <p id="query-hint" className="px-1 text-xs text-muted">
            {hint}
          </p>
        )
      )}
    </form>
  );
}
