import Link from "next/link";

import { FOCUS_RING } from "@/lib/ui";

import { Orb } from "./Orb";

/** The product name with the small orb. Leads to the landing page. */
export function Logo() {
  return (
    <Link
      href="/"
      className={`group inline-flex w-fit items-center gap-2.5 rounded-sm text-lg font-semibold tracking-tight ${FOCUS_RING}`}
    >
      {/* The orb grows, turns and moves faster while the mouse is on the logo. */}
      <Orb className="size-7 transition-transform duration-300 group-hover:rotate-45 group-hover:scale-125 group-hover:[&>span]:[animation-duration:1.2s] group-active:scale-95" />
      Reps Search
    </Link>
  );
}
