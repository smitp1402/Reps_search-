"use client";

import {
  BookOpenCheck,
  Check,
  CircleSlash,
  Copy,
  Lightbulb,
  ShieldAlert,
  Square,
  TriangleAlert,
  Volume2,
} from "lucide-react";
import { useState } from "react";

import { splitAnswer } from "@/lib/answerParts";
import type { AnswerState } from "@/lib/answerState";
import type { Tier } from "@/lib/types";
import { CARD, FOCUS_RING, SOFT_BUTTON } from "@/lib/ui";

import { Orb, type OrbState } from "./Orb";
import { TracePanel } from "./TracePanel";

/** The "Listen" control. Missing when the browser has no voice or reading aloud is off. */
export interface ListenControl {
  speaking: boolean;
  failed: boolean;
  onListen: () => void;
  onStop: () => void;
}

interface AnswerPanelProps {
  answer: AnswerState;
  listen: ListenControl | null;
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

const ICON_BUTTON = `inline-flex size-9 items-center justify-center rounded-lg text-muted transition-colors duration-150 hover:bg-surface-soft hover:text-foreground active:opacity-80 ${FOCUS_RING}`;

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
    <p className="whitespace-pre-wrap break-words text-base leading-7 sm:text-lg sm:leading-8">
      {splitAnswer(text).map((part, position) =>
        part.kind === "text" ? (
          <span key={position}>{part.text}</span>
        ) : known.has(part.index) ? (
          <a
            key={position}
            href={`#source-${part.index}`}
            className={`mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-sm bg-primary px-1 align-text-top text-xs font-semibold text-primary-foreground no-underline transition-opacity duration-150 hover:opacity-80 ${FOCUS_RING}`}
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

function CopyButton({ text }: { text: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
    window.setTimeout(() => setState("idle"), 2000);
  }

  return (
    <>
      <button
        type="button"
        onClick={() => void copy()}
        aria-label="Copy the answer"
        className={ICON_BUTTON}
      >
        {state === "copied" ? (
          <Check className="size-4 text-success" aria-hidden="true" />
        ) : (
          <Copy className="size-4" aria-hidden="true" />
        )}
      </button>
      <span aria-live="polite" className="text-xs text-muted">
        {state === "copied" && "Copied"}
        {state === "failed" && "Could not copy"}
      </span>
    </>
  );
}

export function AnswerPanel({ answer, listen }: AnswerPanelProps) {
  if (answer.status === "idle") {
    return null;
  }
  const badge = answer.tier ? TIER_BADGES[answer.tier] : null;
  const known = new Set(answer.citations.map((citation) => citation.index));
  const isStreaming = answer.status === "streaming";
  const isBusy = answer.status === "waiting" || isStreaming;
  const isFinished = answer.status === "done" && Boolean(answer.text);
  const orbState: OrbState = isBusy
    ? "thinking"
    : listen?.speaking
      ? "speaking"
      : "idle";
  const ordered = [...answer.citations].sort(
    (first, second) => first.index - second.index,
  );

  return (
    <div className="flex animate-fade-up items-start gap-3">
      <Orb className="mt-1 hidden size-9 sm:inline-block" state={orbState} />
      <section
        aria-label="Answer"
        aria-busy={isBusy}
        className={`${CARD} flex min-w-0 flex-1 flex-col gap-4 p-5 sm:p-6`}
      >
        {badge && (
          <p className="inline-flex w-fit items-center gap-1.5 rounded-full bg-primary-soft px-2.5 py-1 text-xs font-semibold text-primary">
            <badge.icon className="size-3.5" aria-hidden="true" />
            {badge.label}
          </p>
        )}

        {answer.status === "waiting" && <Skeleton />}

        {answer.text && (
          <div aria-live={isStreaming ? "off" : "polite"}>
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
          <p
            role="alert"
            className="flex items-start gap-2 text-sm text-danger"
          >
            <TriangleAlert
              className="mt-0.5 size-4 shrink-0"
              aria-hidden="true"
            />
            {answer.error}
          </p>
        )}

        {ordered.length > 0 && (
          <ul className="flex flex-wrap gap-2" aria-label="Sources used">
            {ordered.map((citation) => (
              <li key={`${citation.index}-${citation.label}`}>
                <a
                  href={`#source-${citation.index}`}
                  title={citation.label}
                  className={`inline-flex max-w-72 items-center gap-2 rounded-sm border border-border bg-surface-soft px-2 py-1 text-xs font-medium transition-colors duration-150 hover:border-primary hover:text-primary ${FOCUS_RING}`}
                >
                  <span className="font-semibold">{citation.index}</span>
                  <span className="truncate">
                    {citation.file_name} · {citation.location}
                  </span>
                </a>
              </li>
            ))}
          </ul>
        )}

        {isFinished && (
          <div className="flex flex-wrap items-center gap-1.5">
            {listen &&
              (listen.speaking ? (
                <button
                  type="button"
                  onClick={listen.onStop}
                  className={`${SOFT_BUTTON} h-9 px-3 text-sm`}
                >
                  <Square className="size-3.5" aria-hidden="true" />
                  Stop
                </button>
              ) : (
                <button
                  type="button"
                  onClick={listen.onListen}
                  className={`${SOFT_BUTTON} h-9 px-3 text-sm`}
                >
                  <Volume2 className="size-4" aria-hidden="true" />
                  Listen
                </button>
              ))}
            <CopyButton text={answer.text} />
            {listen?.failed && (
              <span role="alert" className="text-xs text-danger">
                Your browser could not read this aloud.
              </span>
            )}
          </div>
        )}

        {answer.trace.length > 0 && <TracePanel trace={answer.trace} />}
      </section>
    </div>
  );
}
