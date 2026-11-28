"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { ChatWorkspace } from "@/components/ChatWorkspace";
import { wasLoggedOut } from "@/lib/session";
import { useSelectedUser } from "@/lib/useSelectedUser";

/** The chat page. It needs a chosen user; without one the visitor is sent away. */
export default function SearchPage() {
  const router = useRouter();
  const { ready, user } = useSelectedUser();

  // Nobody selected: after "Log out" go to the landing page; otherwise (for example the
  // address was opened directly) choose a user first.
  useEffect(() => {
    if (ready && !user) {
      router.replace(wasLoggedOut() ? "/" : "/onboarding");
    }
  }, [ready, user, router]);

  if (!user) {
    return (
      <main className="p-4">
        <div
          className="h-6 w-48 animate-pulse rounded-sm bg-border"
          role="status"
          aria-label="Loading"
        />
      </main>
    );
  }

  // A new key per user: the old session, its stream and its answer are thrown away.
  return <ChatWorkspace key={user.id} user={user} />;
}
