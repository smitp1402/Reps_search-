"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { INK_BUTTON } from "@/lib/ui";
import { useSelectedUser } from "@/lib/useSelectedUser";

interface StartLinkProps {
  /** Classes for look and size. The dark button is the default. */
  className?: string;
  withArrow?: boolean;
}

/**
 * "Start searching". Leads to the chat page when a user is already chosen in this tab,
 * otherwise to onboarding, where a user is chosen.
 */
export function StartLink({
  className = `${INK_BUTTON} h-12 px-6 text-base`,
  withArrow = true,
}: StartLinkProps) {
  const { user } = useSelectedUser();
  return (
    <Link href={user ? "/search" : "/onboarding"} className={className}>
      Start searching
      {withArrow && <ArrowRight className="size-4" aria-hidden="true" />}
    </Link>
  );
}
