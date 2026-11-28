"use client";

import { Check, PencilLine, ThumbsDown, ThumbsUp } from "lucide-react";
import { useId, useState } from "react";

import { ApiError, sendFeedback } from "@/lib/api";
import type { AnswerState } from "@/lib/answerState";
import { feedbackBody, MAX_CORRECTION_CHARS, type Vote } from "@/lib/feedback";
import { FIELD, FOCUS_RING, PRIMARY_BUTTON, SOFT_BUTTON } from "@/lib/ui";

const SAVE_FAILED = "Your feedback could not be saved. Please try again.";

interface FeedbackBarProps {
  question: string;
  answer: AnswerState;
  userId: string;
}

const VOTE_BUTTON = `inline-flex size-9 items-center justify-center rounded-lg text-muted transition-colors duration-150 hover:bg-surface-soft hover:text-foreground active:opacity-80 disabled:cursor-not-allowed disabled:opacity-40 aria-pressed:bg-primary-soft aria-pressed:text-primary ${FOCUS_RING}`;

/** Thumbs up, thumbs down and "Correct" for one answer. Saved; it changes no answer. */
export function FeedbackBar({ question, answer, userId }: FeedbackBarProps) {
  const [vote, setVote] = useState<Vote | null>(null);
  const [correcting, setCorrecting] = useState(false);
  const [correction, setCorrection] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedCorrection, setSavedCorrection] = useState(false);
  const fieldId = useId();

  async function save(nextVote: Vote | null, text: string): Promise<boolean> {
    setSaving(true);
    setError(null);
    try {
      await sendFeedback(feedbackBody(question, answer, nextVote, text), userId);
      return true;
    } catch (caught: unknown) {
      setError(caught instanceof ApiError ? caught.message : SAVE_FAILED);
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function chooseVote(chosen: Vote) {
    if (await save(chosen, "")) {
      setVote(chosen);
    }
  }

  async function sendCorrection() {
    if (await save(null, correction)) {
      setSavedCorrection(true);
      setCorrecting(false);
      setCorrection("");
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => void chooseVote("up")}
          disabled={saving || vote === "up"}
          aria-pressed={vote === "up"}
          aria-label="Good answer"
          title="Good answer"
          className={VOTE_BUTTON}
        >
          <ThumbsUp className="size-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={() => void chooseVote("down")}
          disabled={saving || vote === "down"}
          aria-pressed={vote === "down"}
          aria-label="Bad answer"
          title="Bad answer"
          className={VOTE_BUTTON}
        >
          <ThumbsDown className="size-4" aria-hidden="true" />
        </button>
        {!correcting && (
          <button
            type="button"
            onClick={() => setCorrecting(true)}
            disabled={saving}
            className={`${SOFT_BUTTON} h-9 px-3 text-sm`}
          >
            <PencilLine className="size-4" aria-hidden="true" />
            Correct
          </button>
        )}
        <span aria-live="polite" className="text-xs text-muted">
          {vote && "Thanks for your feedback."}
          {savedCorrection && !vote && "Thanks, your correction was saved."}
        </span>
      </div>

      {correcting && (
        <form
          className="flex flex-col gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void sendCorrection();
          }}
        >
          <label htmlFor={fieldId} className="text-sm font-medium">
            What is wrong or missing?
          </label>
          <textarea
            id={fieldId}
            value={correction}
            onChange={(event) => setCorrection(event.target.value)}
            maxLength={MAX_CORRECTION_CHARS}
            rows={3}
            className={FIELD}
          />
          <p className="text-xs text-muted">
            Saved for review. It does not change any answer.
          </p>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={saving || !correction.trim()}
              className={`${PRIMARY_BUTTON} h-9 px-3 text-sm`}
            >
              <Check className="size-4" aria-hidden="true" />
              {saving ? "Saving…" : "Send correction"}
            </button>
            <button
              type="button"
              onClick={() => setCorrecting(false)}
              className={`${SOFT_BUTTON} h-9 px-3 text-sm`}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
