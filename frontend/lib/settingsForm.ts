// Checks for the settings form, done in the browser before anything is sent.
// The server checks the same rules again.

import type { LiveSettings } from "./types";

export const MAX_TEXT_CHARS = 500;

export type TextField = Exclude<keyof LiveSettings, "grounding_threshold">;

export const TEXT_FIELDS: readonly {
  name: TextField;
  label: string;
  hint: string;
}[] = [
  {
    name: "search_boundary_text",
    label: "Search Boundary text",
    hint: "Shown for questions that are not about work.",
  },
  {
    name: "proprietary_text",
    label: "Proprietary Data text",
    hint: "Shown when a company-specific question has no answer in the user's materials.",
  },
  {
    name: "fallback_disclaimer",
    label: "General knowledge disclaimer",
    hint: "Placed before general sales advice.",
  },
  {
    name: "no_submissions_text",
    label: "No submissions text",
    hint: "Shown when a user without practice submissions asks about their practice.",
  },
  {
    name: "mixed_note_text",
    label: "Mixed question note",
    hint: "Added when a question has a work part and an off-topic part.",
  },
];

export type FormValues = Record<TextField, string> & {
  grounding_threshold: string;
};
export type FormErrors = Partial<Record<keyof LiveSettings, string>>;

export function toFormValues(settings: LiveSettings): FormValues {
  return {
    ...settings,
    grounding_threshold: String(settings.grounding_threshold),
  };
}

/** Returns the problems per field. An empty object means the form can be saved. */
export function validateSettings(form: FormValues): FormErrors {
  const errors: FormErrors = {};
  for (const { name, label } of TEXT_FIELDS) {
    const text = form[name].trim();
    if (!text) {
      errors[name] = `${label} cannot be empty.`;
    } else if (text.length > MAX_TEXT_CHARS) {
      errors[name] = `${label} can have at most ${MAX_TEXT_CHARS} characters.`;
    }
  }
  const raw = form.grounding_threshold.trim();
  const threshold = Number(raw);
  if (!raw || !Number.isFinite(threshold) || threshold < 0 || threshold > 1) {
    errors.grounding_threshold =
      "The score limit must be a number from 0 to 1.";
  }
  return errors;
}

export function toLiveSettings(form: FormValues): LiveSettings {
  const texts = Object.fromEntries(
    TEXT_FIELDS.map(({ name }) => [name, form[name].trim()]),
  ) as Record<TextField, string>;
  return { ...texts, grounding_threshold: Number(form.grounding_threshold) };
}
