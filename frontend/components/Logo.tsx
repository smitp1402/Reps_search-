import Link from "next/link";

import { FOCUS_RING } from "@/lib/ui";

import { Orb } from "./Orb";

/** The product name with the small orb. Leads to the landing page. */
export function Logo() {
  return (
    <Link
      href="/"
      className={`inline-flex w-fit items-center gap-2.5 rounded-sm text-lg font-semibold tracking-tight ${FOCUS_RING}`}
    >
      <Orb className="size-7" />
      Reps Search
    </Link>
  );
}
