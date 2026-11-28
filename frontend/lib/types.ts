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
  /** The PDF page, so the file can open there. Missing in answers saved earlier. */
  page?: number | null;
  /** The exact text the citation points at, shortened. */
  excerpt?: string;
};

export type TraceEvent = { type: "trace"; step: string; detail: string };

/** Throw away the answer text shown so far and show this text instead. */
export type ReplaceEvent = { type: "replace"; text: string };

/** One Rep the user could look at next. */
export type Recommendation = {
  rep_id: string;
  title: string;
  play_title: string;
  rep_type: "watch" | "practice";
  /** Why it is suggested. Written by the backend's rules. */
  reason: string;
  /** What the Rep asks the user to do. */
  task: string;
  asset_id: string | null;
  has_file: boolean;
  has_thumbnail: boolean;
};

export type RecommendationsEvent = {
  type: "recommendations";
  items: Recommendation[];
};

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
  | RecommendationsEvent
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
