// State of one answer on screen, and how each stream event changes it.
// Every update returns a new object; nothing is changed in place.

import type {
  CitationEvent,
  Recommendation,
  StreamEvent,
  Tier,
  TraceEvent,
} from "./types";

/**
 * "done": the stream finished and the backend ran its checks.
 * "stopped": the user stopped it, or the connection ended first; the text was not checked.
 */
export type AnswerStatus =
  | "idle"
  | "waiting"
  | "streaming"
  | "done"
  | "stopped"
  | "error";

export interface AnswerState {
  status: AnswerStatus;
  text: string;
  citations: CitationEvent[];
  trace: TraceEvent[];
  /** Reps to look at next. Empty for refusals and general advice. */
  recommendations: Recommendation[];
  error: string | null;
  /** Which path produced the answer. Known only when the stream is done. */
  tier: Tier | null;
}

export type AnswerAction =
  | { kind: "start" }
  | { kind: "event"; event: StreamEvent }
  | { kind: "fail"; message: string }
  | { kind: "stop" }
  | { kind: "reset" };

export const INITIAL_ANSWER: AnswerState = {
  status: "idle",
  text: "",
  citations: [],
  trace: [],
  recommendations: [],
  error: null,
  tier: null,
};

function applyEvent(state: AnswerState, event: StreamEvent): AnswerState {
  switch (event.type) {
    case "token":
      return { ...state, status: "streaming", text: state.text + event.text };
    case "citation":
      return { ...state, citations: [...state.citations, event] };
    case "trace":
      return { ...state, trace: [...state.trace, event] };
    case "replace":
      // A check failed after the text was shown: drop the text and its sources.
      return { ...state, text: event.text, citations: [] };
    case "recommendations":
      return { ...state, recommendations: event.items };
    case "error":
      return { ...state, status: "error", error: event.message };
    case "done":
      // An error event may come just before "done"; keep the error state then.
      return state.status === "error"
        ? state
        : { ...state, status: "done", tier: event.tier };
  }
}

/** The only way an answer on screen changes. Returns a new state each time. */
export function answerReducer(
  state: AnswerState,
  action: AnswerAction,
): AnswerState {
  switch (action.kind) {
    case "start":
      return { ...INITIAL_ANSWER, status: "waiting" };
    case "event":
      return applyEvent(state, action.event);
    case "fail":
      return { ...state, status: "error", error: action.message };
    case "stop":
      return state.status === "waiting" || state.status === "streaming"
        ? { ...state, status: "stopped" }
        : state;
    case "reset":
      return INITIAL_ANSWER;
  }
}
