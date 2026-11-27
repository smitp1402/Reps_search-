// Shapes shared with the backend. They mirror `backend/app/schemas.py`; change both together.

export type TokenEvent = { type: "token"; text: string };

export type CitationEvent = {
  type: "citation";
  index: number;
  file_name: string;
  location: string;
  kind: string;
  asset_id: string | null;
  has_file: boolean;
};

export type TraceEvent = { type: "trace"; step: string; detail: string };

export type ErrorEvent = { type: "error"; message: string };

export type DoneEvent = { type: "done"; outcome: "answered" | "refused" | "error" };

export type StreamEvent = TokenEvent | CitationEvent | TraceEvent | ErrorEvent | DoneEvent;

export type ApiEnvelope<T> = {
  success: boolean;
  data: T | null;
  error: string | null;
};
