"use client";

import {
  AudioLines,
  FileText,
  Image as ImageIcon,
  MessageSquareText,
  Video,
} from "lucide-react";

import type { CitationEvent } from "@/lib/types";
import { CARD } from "@/lib/ui";

import { AssetThumbnail } from "./AssetThumbnail";
import { OpenFileButton } from "./OpenFileButton";

interface SourcesPanelProps {
  citations: CitationEvent[];
  userId: string;
  /** The question these sources belong to. Shown when the page holds more than one answer. */
  question?: string | null;
}

const KIND_ICONS: Record<string, typeof FileText> = {
  pdf: FileText,
  audio: AudioLines,
  video: Video,
  image: ImageIcon,
  feedback: MessageSquareText,
  text: MessageSquareText,
};

function Citation({
  citation,
  userId,
}: {
  citation: CitationEvent;
  userId: string;
}) {
  const Icon = KIND_ICONS[citation.kind] ?? FileText;
  const assetId = citation.asset_id;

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
      {citation.excerpt && (
        <blockquote className="break-words border-l-2 border-primary pl-3 text-sm leading-6 text-muted">
          {citation.excerpt}
        </blockquote>
      )}
      {assetId && citation.has_thumbnail && (
        <AssetThumbnail
          assetId={assetId}
          userId={userId}
          label={citation.file_name}
        />
      )}
      {assetId && citation.has_file && (
        <OpenFileButton
          assetId={assetId}
          userId={userId}
          page={citation.page ?? null}
        />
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
      className={`${CARD} flex animate-fade-up flex-col gap-4 p-5 xl:min-h-0 xl:flex-1 xl:overflow-y-auto`}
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
