import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { INK_BUTTON } from "@/lib/ui";

interface StartLinkProps {
  /** Classes for look and size. The dark button is the default. */
  className?: string;
  withArrow?: boolean;
}

/**
 * "Start searching". Always opens onboarding, so the company and the person are chosen
 * (or confirmed) every time someone starts from the landing page.
 */
export function StartLink({
  className = `${INK_BUTTON} group h-12 px-6 text-base`,
  withArrow = true,
}: StartLinkProps) {
  return (
    <Link href="/onboarding" className={className}>
      Start searching
      {withArrow && (
        <ArrowRight
          className="size-4 transition-transform duration-200 group-hover:translate-x-1"
          aria-hidden="true"
        />
      )}
    </Link>
  );
}
