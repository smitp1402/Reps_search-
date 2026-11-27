"use client";

import { ArrowLeft, Check, RotateCcw, Save, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";

import {
  ApiError,
  getSettings,
  isAbortError,
  resetSettings,
  saveSettings,
} from "@/lib/api";
import {
  type FormErrors,
  type FormValues,
  MAX_TEXT_CHARS,
  TEXT_FIELDS,
  toFormValues,
  toLiveSettings,
  validateSettings,
} from "@/lib/settingsForm";
import type { SettingsView } from "@/lib/types";

const LOAD_FAILED = "The settings could not be loaded. Please try again.";
const SAVE_FAILED = "The settings could not be saved. Please try again.";

const FIELD_CLASS =
  "w-full rounded-lg border border-border bg-surface px-3 py-2 text-base transition-colors " +
  "duration-150 hover:border-muted focus-visible:outline-2 focus-visible:outline-offset-2 " +
  "focus-visible:outline-primary aria-[invalid=true]:border-danger";
const SECONDARY_BUTTON =
  "inline-flex h-11 items-center gap-2 rounded-lg border border-border px-4 text-base font-medium " +
  "transition-colors duration-150 hover:border-primary hover:text-primary " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary " +
  "disabled:cursor-not-allowed disabled:opacity-40";

type Status =
  | { kind: "idle" }
  | { kind: "busy" }
  | { kind: "saved"; message: string }
  | { kind: "failed"; message: string };

function messageOf(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

export default function SettingsPage() {
  const [view, setView] = useState<SettingsView | null>(null);
  const [form, setForm] = useState<FormValues | null>(null);
  const [errors, setErrors] = useState<FormErrors>({});
  const [loadError, setLoadError] = useState<string | null>(null);
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getSettings(controller.signal)
      .then((loaded) => {
        setView(loaded);
        setForm(toFormValues(loaded.values));
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setLoadError(messageOf(error, LOAD_FAILED));
        }
      });
    return () => controller.abort();
  }, [attempt]);

  function update(name: keyof FormValues, value: string) {
    setForm((current) => (current ? { ...current, [name]: value } : current));
    setStatus({ kind: "idle" });
  }

  function apply(loaded: SettingsView, message: string) {
    setView(loaded);
    setForm(toFormValues(loaded.values));
    setErrors({});
    setStatus({ kind: "saved", message });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form) {
      return;
    }
    const found = validateSettings(form);
    setErrors(found);
    if (Object.keys(found).length > 0) {
      setStatus({
        kind: "failed",
        message: "Nothing was saved. Please fix the marked fields.",
      });
      return;
    }
    setStatus({ kind: "busy" });
    try {
      apply(
        await saveSettings(toLiveSettings(form)),
        "Saved. The next search uses these values.",
      );
    } catch (error: unknown) {
      setStatus({ kind: "failed", message: messageOf(error, SAVE_FAILED) });
    }
  }

  async function handleReset() {
    setStatus({ kind: "busy" });
    try {
      apply(await resetSettings(), "The default values are back.");
    } catch (error: unknown) {
      setStatus({ kind: "failed", message: messageOf(error, SAVE_FAILED) });
    }
  }

  const busy = status.kind === "busy";

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10">
      <header className="flex flex-col gap-3 border-b border-border pb-5">
        <Link
          href="/"
          className="inline-flex w-fit items-center gap-1.5 rounded-sm text-sm font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Reps Search
        </Link>
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="text-sm text-muted">
          The fixed texts and the score limit. Saved values apply to the next
          search, without a restart. They never change who may see what.
        </p>
      </header>

      {loadError && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 text-sm text-danger"
        >
          <span>{loadError}</span>
          <button
            type="button"
            onClick={() => setAttempt((count) => count + 1)}
            className="rounded-sm underline underline-offset-2 hover:no-underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            Try again
          </button>
        </div>
      )}

      {!form && !loadError && (
        <div
          className="flex flex-col gap-4"
          role="status"
          aria-label="Loading settings"
        >
          {[0, 1, 2].map((row) => (
            <div
              key={row}
              className="h-20 animate-pulse rounded-lg bg-border"
            />
          ))}
        </div>
      )}

      {form && view && (
        <form
          onSubmit={handleSubmit}
          noValidate
          className="flex flex-col gap-6"
        >
          {TEXT_FIELDS.map(({ name, label, hint }) => {
            const error = errors[name];
            const isChanged = view.changed.includes(name);
            return (
              <div key={name} className="flex flex-col gap-1.5">
                <label
                  htmlFor={name}
                  className="flex items-center gap-2 text-sm font-medium"
                >
                  {label}
                  {isChanged && (
                    <span className="rounded-sm border border-border px-1.5 text-xs font-normal text-muted">
                      changed
                    </span>
                  )}
                </label>
                <textarea
                  id={name}
                  rows={2}
                  value={form[name]}
                  maxLength={MAX_TEXT_CHARS + 1}
                  onChange={(event) => update(name, event.target.value)}
                  aria-invalid={Boolean(error)}
                  aria-describedby={`${name}-help`}
                  className={FIELD_CLASS}
                />
                <p
                  id={`${name}-help`}
                  className={
                    error ? "text-sm text-danger" : "text-sm text-muted"
                  }
                >
                  {error ?? hint}
                </p>
              </div>
            );
          })}

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="grounding_threshold"
              className="flex items-center gap-2 text-sm font-medium"
            >
              Score limit
              {view.changed.includes("grounding_threshold") && (
                <span className="rounded-sm border border-border px-1.5 text-xs font-normal text-muted">
                  changed
                </span>
              )}
            </label>
            <input
              id="grounding_threshold"
              type="text"
              inputMode="decimal"
              value={form.grounding_threshold}
              onChange={(event) =>
                update("grounding_threshold", event.target.value)
              }
              aria-invalid={Boolean(errors.grounding_threshold)}
              aria-describedby="grounding_threshold-help"
              className={`${FIELD_CLASS} h-11 max-w-40`}
            />
            <p
              id="grounding_threshold-help"
              className={
                errors.grounding_threshold
                  ? "text-sm text-danger"
                  : "text-sm text-muted"
              }
            >
              {errors.grounding_threshold ??
                "From 0 to 1. A search whose best match scores lower counts as “nothing found”."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={busy}
              className="inline-flex h-11 items-center gap-2 rounded-lg bg-primary px-5 text-base font-medium text-primary-foreground transition-opacity duration-150 hover:opacity-90 active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Save className="size-4" aria-hidden="true" />
              {busy ? "Saving…" : "Save"}
            </button>
            <button
              type="button"
              onClick={() => void handleReset()}
              disabled={busy || view.changed.length === 0}
              className={SECONDARY_BUTTON}
            >
              <RotateCcw className="size-4" aria-hidden="true" />
              Reset to defaults
            </button>
          </div>

          <div aria-live="polite" className="min-h-5">
            {status.kind === "saved" && (
              <p className="flex items-center gap-1.5 text-sm text-muted">
                <Check className="size-4 text-primary" aria-hidden="true" />
                {status.message}
              </p>
            )}
            {status.kind === "failed" && (
              <p
                role="alert"
                className="flex items-start gap-1.5 text-sm text-danger"
              >
                <TriangleAlert
                  className="mt-0.5 size-4 shrink-0"
                  aria-hidden="true"
                />
                {status.message}
              </p>
            )}
          </div>

          <section
            aria-labelledby="models"
            className="flex flex-col gap-2 border-t border-border pt-5"
          >
            <h2 id="models" className="text-sm font-semibold">
              Models (read-only)
            </h2>
            <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[10rem_1fr]">
              <dt className="text-muted">Classifier</dt>
              <dd>{view.classifier_model}</dd>
              <dt className="text-muted">Answers</dt>
              <dd>{view.answer_model}</dd>
              <dt className="text-muted">Embeddings</dt>
              <dd>{view.embedding_model}</dd>
            </dl>
            <p className="text-sm text-muted">
              Model names are set in the environment file.
            </p>
          </section>
        </form>
      )}
    </main>
  );
}
