// Shapes shared with the backend. They mirror `backend/app/core/schemas.py`; change both together.

export type TokenEvent = { type: "token"; text: string };

export type CitationEvent = {
  type: "citation";
  index: number;
  file_name: string;
  location: string;
  kind: string;
  asset_id: string | null;
  has_file: boolean;
  has_thumbnail: boolean;
  /** The full citation text, for example "[amproxin_guide.pdf: Page 1 – Table 1]". */
  label: string;
};

export type TraceEvent = { type: "trace"; step: string; detail: string };

/** Throw away the answer text shown so far and show this text instead. */
export type ReplaceEvent = { type: "replace"; text: string };

export type ErrorEvent = { type: "error"; message: string };

export type Tier =
  | "grounded"
  | "structured"
  | "general_fallback"
  | "search_boundary"
  | "proprietary_guardrail"
  | "no_submissions"
  | "greeting";

export type DoneEvent = {
  type: "done";
  outcome: "answered" | "refused" | "error";
  tier: Tier | null;
};

export type StreamEvent =
  | TokenEvent
  | CitationEvent
  | TraceEvent
  | ReplaceEvent
  | ErrorEvent
  | DoneEvent;

export type ApiEnvelope<T> = {
  success: boolean;
  data: T | null;
  error: string | null;
};

export type Company = { id: string; name: string; description: string };

export type UserItem = {
  id: string;
  username: string;
  display_name: string;
  role: string;
};

export type Me = {
  id: string;
  username: string;
  display_name: string;
  company_id: string;
  company_name: string;
  plays: string[];
  submissions: number;
};

/** The values that can be changed on the settings page. */
export type LiveSettings = {
  search_boundary_text: string;
  proprietary_text: string;
  fallback_disclaimer: string;
  no_submissions_text: string;
  mixed_note_text: string;
  grounding_threshold: number;
};

export type SettingsView = {
  values: LiveSettings;
  defaults: LiveSettings;
  changed: string[];
  classifier_model: string;
  answer_model: string;
  embedding_model: string;
};
