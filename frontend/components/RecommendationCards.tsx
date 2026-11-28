import { Eye, Mic } from "lucide-react";

import type { Recommendation } from "@/lib/types";
import { CARD } from "@/lib/ui";

import { AssetThumbnail } from "./AssetThumbnail";
import { OpenFileButton } from "./OpenFileButton";

interface RecommendationCardsProps {
  items: Recommendation[];
  userId: string;
}

const REP_TYPES = {
  watch: { label: "Watch", icon: Eye },
  practice: { label: "Practice", icon: Mic },
} as const;

function RecommendationCard({
  item,
  userId,
}: {
  item: Recommendation;
  userId: string;
}) {
  const type = REP_TYPES[item.rep_type];

  return (
    <li className={`${CARD} flex flex-col gap-3 rounded-xl p-4`}>
      <p className="flex items-center gap-1.5 text-xs font-semibold text-primary">
        <type.icon className="size-4 shrink-0" aria-hidden="true" />
        {type.label}
      </p>
      <div className="flex flex-col gap-0.5">
        <h3 className="break-words text-sm font-semibold">{item.title}</h3>
        <p className="text-xs text-muted">{item.play_title}</p>
      </div>
      {item.asset_id && item.has_thumbnail && (
        <AssetThumbnail
          assetId={item.asset_id}
          userId={userId}
          label={item.title}
        />
      )}
      <p className="break-words text-sm text-muted">{item.task}</p>
      <p className="mt-auto w-fit rounded-full bg-primary-soft px-2.5 py-1 text-xs font-medium text-primary">
        {item.reason}
      </p>
      {item.asset_id && item.has_file && (
        <OpenFileButton assetId={item.asset_id} userId={userId} />
      )}
    </li>
  );
}

/** Reps from the user's own Plays to look at after an answer. Nothing when there are none. */
export function RecommendationCards({
  items,
  userId,
}: RecommendationCardsProps) {
  if (items.length === 0) {
    return null;
  }
  return (
    <div className="flex animate-fade-up flex-col gap-2 sm:pl-12">
      <p className="text-xs font-semibold uppercase tracking-widest text-muted">
        Recommended next
      </p>
      <ul
        aria-label="Recommended next"
        className="grid grid-cols-[repeat(auto-fill,minmax(14rem,1fr))] gap-3"
      >
        {items.map((item) => (
          <RecommendationCard key={item.rep_id} item={item} userId={userId} />
        ))}
      </ul>
    </div>
  );
}
