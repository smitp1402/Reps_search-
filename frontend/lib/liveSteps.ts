// What the pipeline is doing now, from the trace steps that arrived so far.
// These are the real steps of the backend, shown while the answer is prepared.

import type { TraceEvent } from "./types";

const AFTER_STEP: Record<string, string> = {
  classify: "Checking what you may see…",
  access: "Searching your materials…",
  search: "Writing the answer…",
  names: "Writing the answer…",
  scores: "Reading your records…",
  plays: "Reading your records…",
};

export function nextActivity(trace: readonly TraceEvent[]): string {
  const last = trace.at(-1);
  if (!last) {
    return "Reading your question…";
  }
  return AFTER_STEP[last.step] ?? "Finishing…";
}
