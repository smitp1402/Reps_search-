"use client";

import {
  FileText,
  type LucideIcon,
  Mic,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { useState } from "react";

import { CARD, FOCUS_RING } from "@/lib/ui";

interface Example {
  id: string;
  tab: string;
  icon: LucideIcon;
  question: string;
  badge: string;
  answer: string;
  /** The source line under the answer. Missing for answers without a source. */
  source?: { name: string; place: string };
}

// Fixed examples that show the four kinds of answer. They are not live results.
const EXAMPLES: readonly Example[] = [
  {
    id: "product",
    tab: "Ask about a product",
    icon: FileText,
    question: "What is the eradication rate for Streptococcus pneumoniae?",
    badge: "From your materials",
    answer:
      "Amproxin's eradication rate is 94.2%, against 88.5% for the standard macrolide.",
    source: { name: "amproxin_guide.pdf", place: "Page 1 – Table 1" },
  },
  {
    id: "pitch",
    tab: "Ask about your own pitch",
    icon: Mic,
    question: "When did I mention cooling energy costs?",
    badge: "From your materials",
    answer:
      "You said GridMaster reduces cooling costs by up to 32 percent, at 00:26–00:38 of your pitch.",
    source: { name: "Your pitch (audio)", place: "00:26–00:38" },
  },
  {
    id: "scores",
    tab: "Check your scores",
    icon: TrendingUp,
    question: "What's my average score?",
    badge: "From your records",
    answer:
      "The answer is counted from your own score records, not written by the AI model. You see the average and each score with the name of its exercise.",
  },
  {
    id: "scope",
    tab: "Out-of-scope questions",
    icon: ShieldCheck,
    question: "Who won the football game last night?",
    badge: "Outside professional scope",
    answer:
      "I am a specialized search engine for your assigned Reps materials. I cannot assist with queries outside of your professional scope.",
  },
];

/** Four buttons on the left, one example question and answer on the right. */
export function ProductPreview() {
  const [activeId, setActiveId] = useState(EXAMPLES[0].id);
  const active = EXAMPLES.find((item) => item.id === activeId) ?? EXAMPLES[0];

  return (
    <div
      className={`${CARD} grid gap-5 p-4 sm:p-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]`}
    >
      <div
        role="group"
        aria-label="Kinds of question"
        className="flex flex-col gap-1.5"
      >
        {EXAMPLES.map(({ id, tab, icon: Icon }) => {
          const selected = id === active.id;
          return (
            <button
              key={id}
              type="button"
              aria-pressed={selected}
              onClick={() => setActiveId(id)}
              className={`group flex min-h-14 items-center gap-3 rounded-xl px-5 text-left text-base transition-colors duration-200 ${FOCUS_RING} ${
                selected
                  ? "bg-primary font-semibold text-primary-foreground"
                  : "hover:bg-primary-soft hover:text-primary"
              }`}
            >
              <Icon
                className="size-5 shrink-0 transition-transform duration-200 group-hover:scale-125"
                aria-hidden="true"
              />
              {tab}
            </button>
          );
        })}
      </div>

      <div
        role="region"
        aria-label={`Example: ${active.tab}`}
        aria-live="polite"
        className="flex flex-col gap-4 rounded-2xl border border-feature-border bg-feature p-5 sm:p-8"
      >
        <p className="w-fit max-w-full rounded-xl bg-feature-foreground/15 px-4 py-2 text-sm font-medium text-feature-foreground">
          {active.question}
        </p>
        <div
          key={active.id}
          className="flex animate-fade-up flex-col gap-3 rounded-xl bg-surface p-5 text-foreground"
        >
          <p className="w-fit rounded-full bg-primary-soft px-2.5 py-0.5 text-xs font-semibold text-primary">
            {active.badge}
          </p>
          <p className="text-base leading-7 sm:text-lg">{active.answer}</p>
          {active.source && (
            <p className="flex items-center gap-3 rounded-lg bg-surface-soft px-3 py-2.5">
              <span className="inline-flex size-6 shrink-0 items-center justify-center rounded-sm bg-primary text-xs font-semibold text-primary-foreground">
                1
              </span>
              <span className="flex min-w-0 flex-col">
                <span className="truncate text-sm font-semibold">
                  {active.source.name}
                </span>
                <span className="text-xs text-muted">
                  {active.source.place}
                </span>
              </span>
            </p>
          )}
        </div>
        <p className="text-xs text-feature-foreground/80">
          An example of the answer format, not a live result.
        </p>
      </div>
    </div>
  );
}
