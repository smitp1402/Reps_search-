"use client";

import {
  BookOpenCheck,
  CircleSlash,
  Lightbulb,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";

import { splitAnswer } from "@/lib/answerParts";
import type { AnswerState } from "@/lib/answerState";
import type { Tier } from "@/lib/types";

import { CitationList } from "./CitationList";
import { TracePanel } from "./TracePanel";

interface AnswerPanelProps {
  answer: AnswerState;
  userId: string;
}

const TIER_BADGES: Record<Tier, { label: string; icon: typeof BookOpenCheck }> =
  {
    grounded: { label: "From your materials", icon: BookOpenCheck },
    structured: { label: "From your records", icon: BookOpenCheck },
    general_fallback: { label: "General sales knowledge", icon: Lightbulb },
    search_boundary: { label: "Outside professional scope", icon: ShieldAlert },
    proprietary_guardrail: {
      label: "Not in your materials",
      icon: CircleSlash,
    },
    no_submissions: { label: "No practice submissions", icon: CircleSlash },
  };

function Skeleton() {
  return (
    <div
      className="flex flex-col gap-2.5"
      role="status"
      aria-label="Searching your materials"
    >
      <div className="h-4 w-11/12 animate-pulse rounded-sm bg-border" />
      <div className="h-4 w-full animate-pulse rounded-sm bg-border" />
      <div className="h-4 w-3/5 animate-pulse rounded-sm bg-border" />
    </div>
  );
}

/** The answer as plain text. Citation markers become small links to the source list. */
function AnswerText({
  text,
  known,
}: {
  text: string;
  known: ReadonlySet<number>;
}) {
  return (
    <p className="whitespace-pre-wrap break-words text-base leading-7">
      {splitAnswer(text).map((part, position) =>
        part.kind === "text" ? (
          <span key={position}>{part.text}</span>
        ) : known.has(part.index) ? (
          <a
            key={position}
            href={`#source-${part.index}`}
            className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-sm bg-primary px-1 align-text-top text-xs font-medium text-primary-foreground no-underline transition-opacity duration-150 hover:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            aria-label={`Source ${part.index}`}
          >
            {part.index}
          </a>
        ) : (
          <span key={position} className="text-muted">
            [{part.index}]
          </span>
        ),
      )}
    </p>
  );
}

export function AnswerPanel({ answer, userId }: AnswerPanelProps) {
  if (answer.status === "idle") {
    return null;
  }
  const badge = answer.tier ? TIER_BADGES[answer.tier] : null;
  const known = new Set(answer.citations.map((citation) => citation.index));
  const isStreaming = answer.status === "streaming";

  return (
    <section
      aria-label="Answer"
      aria-busy={answer.status === "waiting" || isStreaming}
      className="flex flex-col gap-5 rounded-xl border border-border bg-surface p-5 sm:p-6"
    >
      {badge && (
        <p className="inline-flex items-center gap-1.5 text-sm font-medium text-muted">
          <badge.icon className="size-4" aria-hidden="true" />
          {badge.label}
        </p>
      )}

      {answer.status === "waiting" && <Skeleton />}

      {answer.text && (
        <div aria-live="polite">
          <AnswerText text={answer.text} known={known} />
          {isStreaming && (
            <span
              className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-primary align-middle"
              aria-hidden="true"
            />
          )}
        </div>
      )}

      {answer.status === "done" && !answer.text && (
        <p className="text-sm text-muted">
          The answer was stopped before any text arrived.
        </p>
      )}

      {answer.error && (
        <p role="alert" className="flex items-start gap-2 text-sm text-danger">
          <TriangleAlert
            className="mt-0.5 size-4 shrink-0"
            aria-hidden="true"
          />
          {answer.error}
        </p>
      )}

      {answer.citations.length > 0 && (
        <CitationList citations={answer.citations} userId={userId} />
      )}
      {answer.trace.length > 0 && <TracePanel trace={answer.trace} />}
    </section>
  );
}
