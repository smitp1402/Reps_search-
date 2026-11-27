"use client";

import { Check, RotateCcw, Save, TriangleAlert } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

import { AppearanceCard } from "@/components/AppearanceCard";
import { AppShell } from "@/components/AppShell";
import { LoadError, SkeletonRows } from "@/components/LoadStates";
import { VoiceCard } from "@/components/VoiceCard";
import {
  ApiError,
  getMe,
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
import { CARD, FIELD, OUTLINE_BUTTON, PRIMARY_BUTTON } from "@/lib/ui";
import { useHistory } from "@/lib/useHistory";
import { useLoad } from "@/lib/useLoad";
import { useSelectedUser } from "@/lib/useSelectedUser";

const FORM_ID = "settings-form";
const CHANGED_BADGE =
  "rounded-full bg-primary-soft px-2 py-0.5 text-xs font-semibold text-primary";

const LOAD_FAILED = "The settings could not be loaded. Please try again.";
const SAVE_FAILED = "The settings could not be saved. Please try again.";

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

  // The menu shows the chosen user's Plays and history. The page also works with nobody chosen.
  const { user } = useSelectedUser();
  const me = useLoad(user ? user.id : null, (signal) =>
    getMe(user?.id ?? "", signal),
  );
  const history = useHistory(user ? user.id : null);

  return (
    <AppShell
      active="settings"
      user={user}
      plays={me.state.status === "ready" ? me.state.data.plays : null}
      history={history}
    >
      <main className="flex min-h-0 flex-1 flex-col gap-6 px-1 py-2 lg:overflow-y-auto lg:px-6 lg:py-6">
        <header className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
          <p className="text-base text-muted">
            Saved values apply to the next search. They never change who may see
            what.
          </p>
        </header>

        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <section
            aria-labelledby="texts-title"
            className={`${CARD} flex flex-col gap-5 p-6`}
          >
            <h2 id="texts-title" className="text-lg font-semibold">
              Fixed texts
            </h2>

            {loadError && (
              <LoadError
                message={loadError}
                onRetry={() => setAttempt((count) => count + 1)}
              />
            )}
            {!form && !loadError && (
              <SkeletonRows label="Loading settings" rows={3} height="h-20" />
            )}

            {form && view && (
              <form
                id={FORM_ID}
                onSubmit={handleSubmit}
                noValidate
                className="flex flex-col gap-5"
              >
                {TEXT_FIELDS.map(({ name, label, hint }) => {
                  const error = errors[name];
                  return (
                    <div key={name} className="flex flex-col gap-1.5">
                      <label
                        htmlFor={name}
                        className="flex items-center gap-2 text-sm font-semibold"
                      >
                        {label}
                        {view.changed.includes(name) && (
                          <span className={CHANGED_BADGE}>changed</span>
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
                        className={FIELD}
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

                <div className="flex flex-wrap items-center gap-3">
                  <button
                    type="submit"
                    disabled={busy}
                    className={`${PRIMARY_BUTTON} h-11 px-5 text-base`}
                  >
                    <Save className="size-4" aria-hidden="true" />
                    {busy ? "Saving…" : "Save"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleReset()}
                    disabled={busy || view.changed.length === 0}
                    className={`${OUTLINE_BUTTON} h-11 px-4 text-base`}
                  >
                    <RotateCcw className="size-4" aria-hidden="true" />
                    Reset to defaults
                  </button>
                  <div aria-live="polite">
                    {status.kind === "saved" && (
                      <p className="flex items-center gap-1.5 text-sm text-success">
                        <Check className="size-4" aria-hidden="true" />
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
                </div>
              </form>
            )}
          </section>

          <div className="flex flex-col gap-5">
            <AppearanceCard />
            <VoiceCard />

            {form && view && (
              <>
                <section
                  aria-labelledby="score-title"
                  className={`${CARD} flex flex-col gap-3 p-6`}
                >
                  <h2
                    id="score-title"
                    className="flex items-center gap-2 text-lg font-semibold"
                  >
                    <label htmlFor="grounding_threshold">Score limit</label>
                    {view.changed.includes("grounding_threshold") && (
                      <span className={CHANGED_BADGE}>changed</span>
                    )}
                  </h2>
                  {/* Belongs to the form on the left: the Save button there saves it too. */}
                  <input
                    id="grounding_threshold"
                    form={FORM_ID}
                    type="text"
                    inputMode="decimal"
                    value={form.grounding_threshold}
                    onChange={(event) =>
                      update("grounding_threshold", event.target.value)
                    }
                    aria-invalid={Boolean(errors.grounding_threshold)}
                    aria-describedby="grounding_threshold-help"
                    className={`${FIELD} h-11 max-w-32`}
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
                      "From 0 to 1. A search whose best match scores lower counts as “nothing found”. Saved with the Save button."}
                  </p>
                </section>

                <section
                  aria-labelledby="models"
                  className={`${CARD} flex flex-col gap-3 p-6`}
                >
                  <h2 id="models" className="text-lg font-semibold">
                    Models (read-only)
                  </h2>
                  <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-1.5 text-sm">
                    <dt className="text-muted">Classifier</dt>
                    <dd>{view.classifier_model}</dd>
                    <dt className="text-muted">Answers</dt>
                    <dd>{view.answer_model}</dd>
                    <dt className="text-muted">Embeddings</dt>
                    <dd className="break-all">{view.embedding_model}</dd>
                  </dl>
                  <p className="text-sm text-muted">
                    Model names are set in the environment file.
                  </p>
                </section>
              </>
            )}
          </div>
        </div>
      </main>
    </AppShell>
  );
}
