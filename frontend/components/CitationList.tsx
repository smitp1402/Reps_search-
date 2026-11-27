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

interface CitationListProps {
  citations: CitationEvent[];
  userId: string;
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
        className="h-16 w-28 shrink-0 animate-pulse rounded-sm bg-border"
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
      className="h-16 w-28 shrink-0 rounded-sm border border-border object-cover"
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
      className="flex scroll-mt-4 flex-wrap items-center gap-3 rounded-lg border border-border p-3 transition-colors duration-200 target:border-primary"
    >
      <span className="inline-flex size-6 shrink-0 items-center justify-center rounded-sm bg-primary text-xs font-medium text-primary-foreground">
        {citation.index}
      </span>
      {assetId && citation.has_thumbnail && (
        <Thumbnail
          assetId={assetId}
          userId={userId}
          label={citation.file_name}
        />
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p className="flex items-center gap-1.5 text-sm font-medium">
          <Icon className="size-4 shrink-0 text-muted" aria-hidden="true" />
          <span className="truncate" title={citation.file_name}>
            {citation.file_name}
          </span>
        </p>
        <p className="truncate text-sm text-muted" title={citation.label}>
          {citation.location}
        </p>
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
              className="rounded-sm text-primary underline underline-offset-2 hover:no-underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              Open the file here
            </a>
          </p>
        )}
      </div>
      {assetId && citation.has_file && (
        <button
          type="button"
          onClick={() => void openFile()}
          disabled={opening}
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium transition-colors duration-150 hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
        >
          <ExternalLink className="size-4" aria-hidden="true" />
          {opening ? "Opening…" : "Open file"}
        </button>
      )}
    </li>
  );
}

export function CitationList({ citations, userId }: CitationListProps) {
  const ordered = [...citations].sort(
    (first, second) => first.index - second.index,
  );
  return (
    <div className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold">Sources</h2>
      <ul className="flex flex-col gap-2">
        {ordered.map((citation) => (
          <Citation
            key={`${citation.index}-${citation.label}`}
            citation={citation}
            userId={userId}
          />
        ))}
      </ul>
    </div>
  );
}
