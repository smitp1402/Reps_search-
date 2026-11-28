"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";

import { ApiError, getAssetUrl } from "@/lib/api";
import { atPage } from "@/lib/pdfLink";
import { SOFT_BUTTON, TEXT_LINK } from "@/lib/ui";

const OPEN_FAILED = "The file could not be opened.";

/** Opens the original file of an asset in a new tab, with the user's header.
 *  With a page, a PDF opens at that page. */
export function OpenFileButton({
  assetId,
  userId,
  page = null,
}: {
  assetId: string;
  userId: string;
  page?: number | null;
}) {
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Set when the browser blocked the new tab: the user then gets a normal link.
  const [blockedUrl, setBlockedUrl] = useState<string | null>(null);

  async function openFile() {
    // Open the tab now, inside the click, so the browser does not block it.
    const tab = window.open("", "_blank");
    setOpening(true);
    setError(null);
    try {
      const url = atPage(await getAssetUrl(assetId, userId), page);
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
    <>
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
      <button
        type="button"
        onClick={() => void openFile()}
        disabled={opening}
        className={`${SOFT_BUTTON} h-9 w-fit px-3 text-sm`}
      >
        <ExternalLink className="size-4" aria-hidden="true" />
        {opening ? "Opening…" : page ? `Open page ${page}` : "Open file"}
      </button>
    </>
  );
}
