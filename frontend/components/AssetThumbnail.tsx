"use client";

import { useEffect, useState } from "react";

import { getAssetUrl, isAbortError } from "@/lib/api";

/** The provided preview picture of a video or image. Loaded with the user's header. */
export function AssetThumbnail({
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
