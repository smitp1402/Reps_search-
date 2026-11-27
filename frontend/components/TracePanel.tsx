import { ChevronRight } from "lucide-react";

import type { TraceEvent } from "@/lib/types";

interface TracePanelProps {
  trace: TraceEvent[];
}

const STEP_NAMES: Record<string, string> = {
  classify: "Question type",
  access: "Access",
  search: "Search",
  names: "Name check",
  scores: "Scores",
  plays: "Plays",
  answer: "Answer",
  checks: "Checks",
  route: "Result",
};

/** How the answer was produced. Closed by default. */
export function TracePanel({ trace }: TracePanelProps) {
  return (
    <details className="group border-t border-border pt-4">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 rounded-sm text-sm font-medium text-muted transition-colors duration-150 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary [&::-webkit-details-marker]:hidden">
        <ChevronRight
          className="size-4 transition-transform duration-200 group-open:rotate-90"
          aria-hidden="true"
        />
        How this answer was produced ({trace.length} steps)
      </summary>
      <ol className="mt-3 flex flex-col gap-2">
        {trace.map((step, position) => (
          <li
            key={position}
            className="grid gap-x-3 text-sm sm:grid-cols-[7.5rem_1fr]"
          >
            <span className="font-medium">
              {STEP_NAMES[step.step] ?? step.step}
            </span>
            <span className="text-muted">{step.detail}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}
