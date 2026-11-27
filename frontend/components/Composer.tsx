"use client";

import { ArrowUp, Square } from "lucide-react";
import type { FormEvent, RefObject } from "react";

import { FOCUS_RING } from "@/lib/ui";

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
}: ComposerProps) {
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
          error ? "border-danger" : "border-border"
        }`}
      >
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
        {busy ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Stop the answer"
            className={`${ROUND_BUTTON} border border-border hover:border-danger hover:text-danger active:opacity-80`}
          >
            <Square className="size-4" aria-hidden="true" />
          </button>
        ) : (
          <button
            type="submit"
            aria-label="Ask"
            className={`${ROUND_BUTTON} bg-primary text-primary-foreground hover:opacity-90 active:opacity-80`}
          >
            <ArrowUp className="size-5" aria-hidden="true" />
          </button>
        )}
      </div>
      {error ? (
        <p id="query-error" role="alert" className="px-1 text-sm text-danger">
          {error}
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
