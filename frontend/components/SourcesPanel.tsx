"use client";

import {
  AudioLines,
  ExternalLink,
  FileText,
  Image as ImageIcon,
  MessageSquareText,
  Video,
} from "lucide-react";
import { useEffect, useState } from "react";

import { ApiError, getAssetUrl, isAbortError } from "@/lib/api";
import type { CitationEvent } from "@/lib/types";
import { CARD, SOFT_BUTTON, TEXT_LINK } from "@/lib/ui";

interface SourcesPanelProps {
  citations: CitationEvent[];
  userId: string;
  /** The question these sources belong to. Shown when the page holds more than one answer. */
  question?: string | null;
}

const OPEN_FAILED = "The file could not be opened.";

const KIND_ICONS: Record<string, typeof FileText> = {
  pdf: FileText,
  audio: AudioLines,
  video: Video,
  image: ImageIcon,
  feedback: MessageSquareText,
  text: MessageSquareText,
};

/** The provided preview picture of a video or image. Loaded with the user's header. */
function Thumbnail({
  assetId,
  userId,
  label,
}: {
  assetId: string;
  userId: string;
  label: string;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let created: string | null = null;
    getAssetUrl(assetId, userId, true, controller.signal)
      .then((objectUrl) => {
        created = objectUrl;
        setUrl(objectUrl);
      })
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setFailed(true);
        }
      });
    return () => {
      controller.abort();
      if (created) {
        URL.revokeObjectURL(created);
      }
    };
  }, [assetId, userId]);

  if (failed) {
    return null;
  }
  if (!url) {
    return (
      <div
        className="h-28 w-full animate-pulse rounded-lg bg-border"
        aria-hidden="true"
      />
    );
  }
  return (
    // A blob URL made in the browser: the Next.js image optimizer cannot load it.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={url}
      alt={`Preview of ${label}`}
      className="h-28 w-full rounded-lg border border-border object-cover"
    />
  );
}

function Citation({
  citation,
  userId,
}: {
  citation: CitationEvent;
  userId: string;
}) {
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Set when the browser blocked the new tab: the user then gets a normal link.
  const [blockedUrl, setBlockedUrl] = useState<string | null>(null);
  const Icon = KIND_ICONS[citation.kind] ?? FileText;
  const assetId = citation.asset_id;

  async function openFile() {
    if (!assetId) {
      return;
    }
    // Open the tab now, inside the click, so the browser does not block it.
    const tab = window.open("", "_blank");
    setOpening(true);
    setError(null);
    try {
      const url = await getAssetUrl(assetId, userId);
      if (tab) {
        tab.location.href = url;
      } else {
        setBlockedUrl(url);
      }
    } catch (caught: unknown) {
      tab?.close();
      setError(caught instanceof ApiError ? caught.message : OPEN_FAILED);
    } finally {
      setOpening(false);
    }
  }

  return (
    <li
      id={`source-${citation.index}`}
      className="flex scroll-mt-4 flex-col gap-3 rounded-xl border border-border bg-surface p-4 transition-colors duration-200 target:border-primary"
    >
      <div className="flex items-start gap-3">
        <span className="inline-flex size-6 shrink-0 items-center justify-center rounded-sm bg-primary text-xs font-semibold text-primary-foreground">
          {citation.index}
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <p className="flex items-center gap-1.5 text-sm font-semibold">
            <Icon className="size-4 shrink-0 text-muted" aria-hidden="true" />
            <span className="truncate" title={citation.file_name}>
              {citation.file_name}
            </span>
          </p>
          <p className="text-xs text-muted" title={citation.label}>
            {citation.location}
          </p>
        </div>
      </div>
      {assetId && citation.has_thumbnail && (
        <Thumbnail
          assetId={assetId}
          userId={userId}
          label={citation.file_name}
        />
      )}
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      {blockedUrl && (
        <p className="text-sm text-muted">
          Your browser blocked the new tab.{" "}
          <a
            href={blockedUrl}
            target="_blank"
            rel="noreferrer"
            className={TEXT_LINK}
          >
            Open the file here
          </a>
        </p>
      )}
      {assetId && citation.has_file && (
        <button
          type="button"
          onClick={() => void openFile()}
          disabled={opening}
          className={`${SOFT_BUTTON} h-9 w-fit px-3 text-sm`}
        >
          <ExternalLink className="size-4" aria-hidden="true" />
          {opening ? "Opening…" : "Open file"}
        </button>
      )}
    </li>
  );
}

/** The right side of the chat page: one card per source of the answer on screen. */
export function SourcesPanel({
  citations,
  userId,
  question = null,
}: SourcesPanelProps) {
  const ordered = [...citations].sort(
    (first, second) => first.index - second.index,
  );
  return (
    <section
      aria-labelledby="sources-title"
      className={`${CARD} flex flex-col gap-4 p-5 xl:min-h-0 xl:flex-1 xl:overflow-y-auto`}
    >
      <h2 id="sources-title" className="text-lg font-semibold">
        Sources
      </h2>
      {question && (
        <p className="-mt-2 truncate text-xs text-muted" title={question}>
          For: {question}
        </p>
      )}
      {ordered.length === 0 ? (
        <p className="text-sm leading-6 text-muted">
          The sources of the answer appear here. Each one names the file and the
          exact place, for example a page or a time.
        </p>
      ) : (
        <ul className="flex flex-col gap-3">
          {ordered.map((citation) => (
            <Citation
              key={`${citation.index}-${citation.label}`}
              citation={citation}
              userId={userId}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
