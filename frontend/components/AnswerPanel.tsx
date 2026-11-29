"use client";

import {
  BookOpenCheck,
  Check,
  CircleSlash,
  Hand,
  Copy,
  Lightbulb,
  PanelRight,
  ShieldAlert,
  Square,
  TriangleAlert,
  Volume2,
} from "lucide-react";
import { type MouseEvent, useState } from "react";

import { splitAnswer } from "@/lib/answerParts";
import type { AnswerState } from "@/lib/answerState";
import { nextActivity } from "@/lib/liveSteps";
import type { Tier, TraceEvent } from "@/lib/types";
import { CARD, FOCUS_RING, SOFT_BUTTON } from "@/lib/ui";

import { FeedbackBar } from "./FeedbackBar";
import { type OrbState, RepOrb } from "./Orb";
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
  /** True for the answer whose sources are in the sources panel now. */
  selected: boolean;
  /** Puts this answer's sources into the sources panel. */
  onShowSources: () => void;
  /** The question and user, so the answer can be rated. Missing: no rating. */
  feedback?: { question: string; userId: string };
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
    greeting: { label: "Hello", icon: Hand },
  };

const ICON_BUTTON = `inline-flex size-9 items-center justify-center rounded-lg text-muted transition-colors duration-150 hover:bg-surface-soft hover:text-foreground active:opacity-80 ${FOCUS_RING}`;

/**
 * While the answer is prepared: the real steps of the pipeline as they happen (done
 * steps with a tick, then what it is doing now), like a live "thinking" view.
 */
function LiveSteps({ trace }: { trace: TraceEvent[] }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`${CARD} flex min-w-0 max-w-xl flex-col gap-2 rounded-2xl px-5 py-4`}
    >
      {trace.map((step, position) => (
        <p
          key={position}
          className="flex animate-fade-up items-start gap-2 text-sm text-muted"
        >
          <Check
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <span className="break-words">{step.detail}</span>
        </p>
      ))}
      <p className="flex items-center gap-2 text-sm font-medium">
        <span className="flex items-center gap-1" aria-hidden="true">
          {[0, 1, 2].map((dot) => (
            <span
              key={dot}
              className="size-1.5 animate-dot-bounce rounded-full bg-primary"
              style={{ animationDelay: `${dot * 160}ms` }}
            />
          ))}
        </span>
        <span className="animate-pulse">{nextActivity(trace)}</span>
      </p>
    </div>
  );
}

/** The answer as plain text. Each citation marker opens that source in the side panel. */
function AnswerText({
  text,
  cited,
  onOpenSource,
}: {
  text: string;
  cited: ReadonlySet<number>;
  onOpenSource: (index: number) => void;
}) {
  return (
    <p className="whitespace-pre-wrap break-words text-base leading-7 sm:text-lg sm:leading-8">
      {splitAnswer(text).map((part, position) =>
        part.kind === "text" ? (
          <span key={position}>{part.text}</span>
        ) : cited.has(part.index) ? (
          <button
            key={position}
            type="button"
            onClick={() => onOpenSource(part.index)}
            className={`mx-0.5 inline-flex h-5 min-w-5 cursor-pointer items-center justify-center rounded-sm bg-primary px-1 align-text-top text-xs font-semibold text-primary-foreground transition-opacity duration-150 hover:opacity-80 ${FOCUS_RING}`}
            aria-label={`Show source ${part.index}`}
          >
            {part.index}
          </button>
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

/**
 * One answer: a badge for the path that produced it, the streamed text, its sources,
 * the "Listen" and "Copy" buttons and the steps. Shows three dots while waiting.
 */
export function AnswerPanel({
  answer,
  listen,
  selected,
  onShowSources,
  feedback,
}: AnswerPanelProps) {
  if (answer.status === "idle") {
    return null;
  }
  const badge = answer.tier ? TIER_BADGES[answer.tier] : null;
  const cited = new Set(answer.citations.map((citation) => citation.index));
  const hasSources = cited.size > 0;

  // Show this answer's sources in the side panel, then bring the chosen one into view
  // (after the panel has switched to this answer).
  function openSource(index: number) {
    if (!selected) {
      onShowSources();
    }
    requestAnimationFrame(() =>
      requestAnimationFrame(() =>
        document
          .getElementById(`source-${index}`)
          ?.scrollIntoView({ behavior: "smooth", block: "nearest" }),
      ),
    );
  }

  // A click anywhere on the answer (not on its own buttons) shows its sources.
  function handleClick(event: MouseEvent<HTMLElement>) {
    const target = event.target as Element;
    if (
      !selected &&
      hasSources &&
      !target.closest("a, button, textarea, input, summary")
    ) {
      onShowSources();
    }
  }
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

  if (answer.status === "waiting") {
    return (
      <div className="flex animate-fade-up items-start gap-3">
        <RepOrb className="hidden size-9 sm:inline-flex" state="thinking" />
        <LiveSteps trace={answer.trace} />
      </div>
    );
  }

  return (
    <div className="flex animate-fade-up items-start gap-3">
      <RepOrb className="mt-1 hidden size-9 sm:inline-flex" state={orbState} />
      <section
        aria-label="Answer"
        aria-busy={isBusy}
        onClick={handleClick}
        className={`${CARD} flex min-w-0 flex-1 flex-col gap-4 p-5 transition-shadow duration-200 sm:p-6 ${
          hasSources && selected ? "ring-1 ring-primary/50" : ""
        } ${hasSources && !selected ? "cursor-pointer hover:ring-1 hover:ring-border" : ""}`}
      >
        {badge && (
          <p className="inline-flex w-fit items-center gap-1.5 rounded-full bg-primary-soft px-2.5 py-1 text-xs font-semibold text-primary">
            <badge.icon className="size-3.5" aria-hidden="true" />
            {badge.label}
          </p>
        )}

        {answer.text && (
          <div aria-live={isStreaming ? "off" : "polite"}>
            <AnswerText
              text={answer.text}
              cited={cited}
              onOpenSource={openSource}
            />
            {isStreaming && (
              <span
                className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-primary align-middle"
                aria-hidden="true"
              />
            )}
          </div>
        )}

        {answer.status === "stopped" && (
          <p className="text-sm text-muted">
            {answer.text
              ? "Stopped before the answer was checked. Ask again for a checked answer."
              : "The answer was stopped before any text arrived."}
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

        {ordered.length > 0 && !selected && (
          <button
            type="button"
            onClick={onShowSources}
            className={`${SOFT_BUTTON} h-8 w-fit px-3 text-xs`}
          >
            <PanelRight className="size-3.5" aria-hidden="true" />
            Show{" "}
            {ordered.length === 1 ? "the source" : `${ordered.length} sources`}
          </button>
        )}

        {ordered.length > 0 && selected && (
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

        {isFinished && feedback && answer.tier !== "greeting" && (
          <FeedbackBar
            question={feedback.question}
            answer={answer}
            userId={feedback.userId}
          />
        )}

        {answer.trace.length > 0 && <TracePanel trace={answer.trace} />}
      </section>
    </div>
  );
}
